"""Estimate a head-relative weak-perspective view from independent landmarks on stdin.

Angles in degrees. Head XYZ: right, up, front. Image UV: right, down.
The requested orientation is only a comparison, never a prior on the free fit.
"""
import json
import sys

import numpy as np

from check_targets import nonempty, number, unique_object


def axes(yaw, elevation):
    """Camera right and down in head space, before clockwise image roll."""
    a, e = np.deg2rad(yaw), np.deg2rad(elevation)
    ca, sa, ce, se = np.cos(a), np.sin(a), np.cos(e), np.sin(e)
    right = np.stack([ca, np.zeros_like(ca), -sa], axis=-1)
    down = np.stack([sa * se, -ce, ca * se], axis=-1)
    return right + 1j * down


def solve(xyz, uv, sigma, fixed):
    # For each viewing direction, eliminate scale, roll and image translation
    # by fitting a complex similarity. Robust weights apply to whole landmarks.
    target = uv[:, 0] + 1j * uv[:, 1]

    def evaluate(candidates):
        plane = np.einsum('ik,jk->ij', axes(*candidates.T), xyz)
        weights = np.broadcast_to(sigma ** -2, plane.shape)
        for _ in range(12):
            w = weights / weights.sum(axis=1, keepdims=True)
            pc = (w * plane).sum(axis=1)
            tc = (w * target).sum(axis=1)
            q = plane - pc[:, None]
            beta = (w * q.conj() * (target - tc[:, None])).sum(axis=1) / (w * abs(q)**2).sum(axis=1)
            offset = tc - beta * pc
            r = (plane * beta[:, None] + offset[:, None] - target) / sigma
            rho = np.hypot(1, abs(r))
            weights = 1 / (sigma**2 * rho)
        cost = (abs(r)**2 / (1 + rho)).sum(axis=1)
        i = int(cost.argmin())
        return candidates[i], beta[i], offset[i], float(cost[i])

    # Cover the whole sphere before refining. A fixed component only applies
    # to the additional requested-angle comparison.
    yaw = [fixed['yaw']] if 'yaw' in fixed else range(-180, 180, 20)
    elev = [fixed['elevation']] if 'elevation' in fixed else range(-90, 91, 15)
    grid = np.array(np.meshgrid(yaw, elev), float).reshape(2, -1).T
    angles, beta, offset, cost = evaluate(grid)
    if len(grid) > 1:
        shifts = np.array(np.meshgrid([-1, 0, 1], [-1, 0, 1])).reshape(2, -1).T
        step = np.array([10 if len(yaw) > 1 else 0, 7.5 if len(elev) > 1 else 0])
        for i in range(20):
            tests = angles + step * shifts / 2**i
            tests[:, 0] = (tests[:, 0] + 180) % 360 - 180
            tests[:, 1] = np.clip(tests[:, 1], -90, 90)
            angles, beta, offset, cost = evaluate(tests)
    basis = axes(*angles) * beta
    matrix = np.column_stack([np.vstack([basis.real, basis.imag]), [offset.real, offset.imag]])
    return dict(yaw=float(angles[0]), elevation=float(angles[1]),
                roll=float(np.angle(beta, deg=True)), scale=float(abs(beta)),
                matrix=matrix.tolist(), loss=cost)


def residuals(fit, xyz, uv):
    m = np.asarray(fit['matrix'])
    return xyz @ m[:, :3].T + m[:, 3] - uv


def rms(r):
    return float(np.sqrt(np.mean(np.sum(r*r, axis=1)))) if len(r) else None


def sensitivity(fit, xyz, sigma):
    """Whitened camera Jacobian at the free fit, holding landmark geometry fixed."""
    p = np.array([fit[k] for k in ('yaw', 'elevation', 'roll')])
    x = xyz - xyz.mean(axis=0)

    def project(q):
        v = fit['scale'] * axes(*q[:2]) * np.exp(1j * np.deg2rad(q[2]))
        return np.einsum('ij,j->i', x, v)

    # One radian per rotation, unit log-scale and RMS projected radius per shift.
    base = project(p)
    step = 1e-5
    cols = [(project(p + d) - project(p - d)) / (2 * step)
            for d in np.eye(3) * np.rad2deg(step)]
    unit = np.full(len(x), np.sqrt(np.mean(abs(base)**2)))
    jac = np.column_stack(cols + [base, unit, 1j * unit]) / sigma[:, None]
    s = np.linalg.svd(np.vstack([jac.real, jac.imag]), compute_uv=False)
    tol = float(1e-7 * s[0])
    rank = int((s > tol).sum())
    return dict(rank=rank, tol=tol, singular_values=s.tolist(),
                condition=float(s[0]/s[-1]) if rank == 6 else None)


def fit_view(record):
    if not nonempty(record['view']) or not isinstance(record['points'], list):
        raise ValueError('Expected a view ID and points list')
    request = record.get('requested', {})
    limits = {'yaw': 180, 'elevation': 90}
    if not isinstance(request, dict) or any(
            k not in limits or not number(v) or abs(v) > limits[k] for k, v in request.items()):
        raise ValueError('Expected yaw in [-180,180] and/or elevation in [-90,90]')
    ids, groups, train, xyz, uv, sigma = [], [], [], [], [], []
    for p in record['points']:
        if (not nonempty(p['id']) or p['id'] in ids or not nonempty(p['group'])
                or p.get('role', 'fit') not in ('fit', 'check')
                or not number(p['sigma']) or p['sigma'] <= 0):
            raise ValueError('Invalid ID, group, role or sigma')
        for key, n in [('xyz', 3), ('uv', 2)]:
            a = p[key]
            if not isinstance(a, list) or len(a) != n or not all(map(number, a)):
                raise ValueError('Invalid ' + key)
        ids.append(p['id'])
        groups.append(p['group'])
        train.append(p.get('role', 'fit') == 'fit')
        xyz.append(p['xyz'])
        uv.append(p['uv'])
        sigma.append(p['sigma'])
    train = np.asarray(train, bool)
    groups = np.asarray(groups, str)
    xyz, uv, sigma = [np.asarray(a, float) for a in (xyz, uv, sigma)]
    out = dict(view=record['view'], requested=request, n_fit=int(train.sum()),
               n_check=int((~train).sum()))

    def supported(use, min_groups):
        return (len(set(groups[use])) >= min_groups and len(np.unique(xyz[use], axis=0)) >= 6
                and np.linalg.matrix_rank(xyz[use] - xyz[use].mean(0)) == 3
                and np.linalg.matrix_rank(uv[use] - uv[use].mean(0)) == 2)

    def run(use, fixed, details=True):
        result = solve(xyz[use], uv[use], sigma[use], fixed)
        r = residuals(result, xyz, uv)
        result.update(fit_rms_px=rms(r[use]), check_rms_px=rms(r[~train]))
        if details:
            result['residual_px'] = dict(zip(ids, r.tolist()))
        else:
            result['omitted_rms_px'] = rms(r[train & ~use])
        return result

    if not supported(train, 3):
        return dict(out, status='INSUFFICIENT', reason='limited landmark support or spatial rank')
    fit = run(train, {})
    fit['jacobian'] = sensitivity(fit, xyz[train], sigma[train])
    out.update(free=fit, status='ESTIMATE', leave_out={})
    if request:
        out['constrained'] = run(train, request)
    for key in sorted(set(groups[train])):
        use = train & (groups != key)
        out['leave_out'][key] = run(use, {}, False) if supported(use, 2) else None
    if abs(fit['elevation']) >= 89.9999 or fit['jacobian']['rank'] < 6:
        out.update(status='INSUFFICIENT', reason='camera parameters degenerate')
        # A matrix can reproject the points even when individual Euler angles
        # are arbitrary. Do not present the arbitrary decomposition as a reading.
        fit['yaw'] = fit['roll'] = None
        if abs(fit['elevation']) < 89.9999:
            fit['elevation'] = None
    return out


if __name__ == '__main__':
    try:
        record = json.load(sys.stdin, object_pairs_hook=unique_object)
        print(json.dumps(fit_view(record), ensure_ascii=False, allow_nan=False, indent=2))
    except (KeyError, TypeError, ValueError, np.linalg.LinAlgError) as exc:
        sys.exit('Invalid camera input or fit: ' + str(exc))
