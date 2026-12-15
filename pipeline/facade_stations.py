"""Fixed-scale registration from homologous elevation and floor-plan stations."""
from statistics import median


def register_stations(fit, held, points_per_ft, sign, *, tolerance_in=2):
    """Use only fit stations to translate; reject reused or displaced holdouts.

    Pairs are (plan feet, elevation PDF points); the caller must establish facade,
    story and jamb identity before making correspondence.
    """
    if points_per_ft <= 0 or sign not in (-1,1) or len(fit)<2 or not held:
        raise ValueError('Need scale, orientation, and independent elevation stations')
    train=[u for u,_ in fit]; control=[u for u,_ in held]
    if max(train)-min(train)<2 or any(abs(a-b)<.05 for a in train for b in control):
        raise ValueError('Elevation holdouts repeat or lack distinct plan stations')
    offsets=[v-sign*points_per_ft*u for u,v in fit]
    origin=median(offsets)
    residual=lambda rows: max(abs(v-(origin+sign*points_per_ft*u))*12/points_per_ft for u,v in rows)
    train_err, test_err=residual(fit),residual(held)
    if max(train_err,test_err)>tolerance_in:
        raise ValueError('Facade registration fails independent station tolerance')
    return origin, dict(fit_stations=len(fit),held_out_stations=len(held),
                        fit_max_in=round(train_err,3),held_out_max_in=round(test_err,3))
