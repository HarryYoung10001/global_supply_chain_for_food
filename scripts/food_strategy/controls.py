"""Coverage and eligibility audit for natural disjoint-supplier controls.

Run after games.py. All volumes are annual tonnes. A pair-weighted total
counts a seller-buyer flow once per candidate containing it, whereas a
distinct-edge total counts that directed flow at most once per group.
Distinct-edge totals from different groups therefore cannot be added.
"""
from season import CROPS, Layer, OUT, np, pd, save, screen


def classify(layer, row):
    s, p = row.s, [row.i, row.j]
    q = layer.q
    d = 0.2 * q[s, p]
    # As in Market, sum only genuinely divertible deliveries. This avoids
    # creating tiny positive budgets through subtraction of large floats.
    pool = q.copy()
    pool[:, p] = 0
    pool[s] = 0
    budget = 0.1 * pool.sum(axis=1)
    cap = np.minimum(np.minimum(0.1 * q[:, p], budget[:, None]), d)
    common = cap.min(axis=1)
    both = bool((cap.sum(axis=0) > 0).all())
    disjoint = both and not (common > 0).any()
    valid = bool(layer.valid[p].all())
    large = common > 0.01 * d.min()
    spare = ((cap.sum(axis=0) - cap) >= 0.05 * d).all(axis=1)
    assert np.isclose(row.initial, d.sum())
    assert (not valid) == (row.category == 'missing_stage')
    assert (valid and not (large & spare).any()) == (row.category == 'no_comparable_routes')
    if not valid:
        reason = 'missing_stage'
    elif not both:
        reason = 'one_or_both_no_alternative'
    elif disjoint:
        reason = 'disjoint'
    elif not large.any():
        reason = 'common_at_most_1pct'
    elif not (large & spare).any():
        reason = 'insufficient_other_routes'
    elif row.category == 'border':
        reason = 'border'
    elif row.category == 'slack':
        reason = 'slack_sampled' if row.sample else 'slack_not_sampled'
    else:
        assert row.category == 'tight' and row.sample
        reason = 'tight_sampled'
    return dict(crop=row.crop, case=row.case, source=row.source, A=row.A, B=row.B,
                s=s, i=row.i, j=row.j, category=row.category, sample=row.sample,
                reason=reason, flow_A=q[s, row.i], flow_B=q[s, row.j],
                valid=valid, both_alt=both, common_sellers=int((common > 0).sum()),
                max_common_t=common.max(), common_over_min_shock=common.max()/d.min(),
                disjoint=disjoint, eligible_control=valid and disjoint)


def volumes(df, q):
    edges = {(r.s, i) for r in df.itertuples() for i in (r.i, r.j)}
    return dict(pairs=len(df), pair_flow_t=(df.flow_A + df.flow_B).sum(),
                edges=len(edges), edge_flow_t=sum(q[s, i] for s, i in sorted(edges)))


def audit(crop):
    layer = Layer(crop)
    panel = pd.read_csv(OUT / f'pairs_{crop}.csv', keep_default_na=False)
    original = screen(layer)
    pd.testing.assert_frame_equal(panel[['case', 'category']], original[['case', 'category']])
    cases = pd.DataFrame(classify(layer, row) for row in panel.itertuples())
    assert (cases['sample'] == cases.reason.isin(['slack_sampled', 'tight_sampled'])).all()
    all_vol = volumes(cases, layer.q)
    assert np.isclose(all_vol['pair_flow_t'] * 0.2, panel.initial.sum())
    groups = dict(candidates=cases, valid=cases[cases.valid],
                  valid_both_alt=cases[cases.valid & cases.both_alt],
                  valid_both_alt_unsampled=cases[cases.valid & cases.both_alt & ~cases['sample']],
                  eligible_control=cases[cases.eligible_control], main=cases[cases['sample']],
                  excluded=cases[~cases['sample']])
    totals = []

    def add(scope, label, sub):
        v = volumes(sub, layer.q)
        totals.append(dict(crop=crop, scope=scope, group=label, **v,
                           pair_share=v['pairs']/all_vol['pairs'],
                           pair_flow_share=v['pair_flow_t']/all_vol['pair_flow_t'],
                           edge_share=v['edges']/all_vol['edges'],
                           edge_flow_share=v['edge_flow_t']/all_vol['edge_flow_t'],
                           world_flow_t=layer.q.sum(),
                           edge_flow_share_world=v['edge_flow_t']/layer.q.sum(),
                           disjoint_pairs=int(sub.disjoint.sum()),
                           min_max_common_t=sub.max_common_t.min()))

    for name, sub in groups.items():
        add('summary', name, sub)
    for name, sub in cases.groupby('category'):
        add('category', name, sub)
    reasons = ['missing_stage', 'one_or_both_no_alternative', 'disjoint',
               'common_at_most_1pct', 'insufficient_other_routes', 'border',
               'slack_not_sampled', 'slack_sampled', 'tight_sampled']
    for name in reasons:
        add('reason', name, cases[cases.reason == name])
    assert sum(r['pairs'] for r in totals if r['scope'] == 'reason') == len(cases)
    # A zero denominator must not be interpreted as zero conflicts.
    print(crop, 'disjoint controls:', len(groups['eligible_control']),
          'out of', len(groups['valid_both_alt_unsampled']), 'eligible unsampled pairs')
    return cases, totals


if __name__ == '__main__':
    results = [audit(crop) for crop in CROPS]
    save(pd.concat([cases for cases, _ in results]), 'control_cases.csv')
    save([r for _, rows in results for r in rows], 'control_coverage.csv')
