"""Checks for scripts/trial_stats.py on hand-made records (standard library only).

    python3 scripts/test_trial_stats.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trial_stats as t
import trial_stats_fetch as f

BASE = dict(groupIds=['a', 'b'], nonInferiorityType='SUPERIORITY', statisticalMethod='ANCOVA', ciPctValue='95', ciNumSides='TWO_SIDED',
            paramType='Mean Difference (Final Values)')


def rec(**kw):
    return dict(BASE, **kw)


def main():
    # t distribution against a textbook value: t = 2.0 with 10 degrees of freedom gives p = 0.0734.
    assert abs(t.t_two_sided_p(2.0, 10) - 0.0734) < 1e-4
    assert t.parse_p('p<.0001') == ('<', 0.0001) and t.parse_p('NS') is None and t.parse_p('= 0.03') == ('=', 0.03)
    assert t.num('1,016') is None and t.num('-0.5') == -0.5

    # Interval far from zero with a large p-value: gross, and nothing ordinary explains it.
    a = rec(pValue='0.80', paramValue='5.0', ciLowerLimit='3.0', ciUpperLimit='7.0')
    kind, imp = t.classify(a)
    assert kind == 'p_large_ci_far' and t.explain(kind, a, imp) == 'unexplained'
    # The same pattern around 1 is a ratio filed as a difference.
    a = rec(pValue='0.80', paramValue='1.02', ciLowerLimit='0.90', ciUpperLimit='1.20')
    kind, imp = t.classify(a)
    assert kind == 'p_large_ci_far' and t.explain(kind, a, imp) == 'ratio posted under a difference label'
    # A real, large odds ratio is not mistaken for a percentage scale.
    a = rec(pValue='<0.001', paramType='Odds Ratio (OR)', paramValue='77.76', ciLowerLimit='47.49', ciUpperLimit='127.33')
    assert t.classify(a)[0] == 'agree'
    # Under a sponsor-typed label the same numbers could be a percentage; with no sign of that the record is left out.
    typed = rec(pValue='<0.001', paramType='Hazard Ratio', paramValue='77.76', ciLowerLimit='47.49', ciUpperLimit='127.33')
    assert t.classify(typed)[0] is None
    pc = rec(pValue='0.50', paramType='Ratio of geometric means', estimateComment='Ratio expressed as a percentage', paramValue='98.1', ciPctValue='90', ciLowerLimit='93.5', ciUpperLimit='102.8')
    assert t.classify(pc)[0] == 'agree'
    # The same statement with a wide interval (100, 30 to 333) cannot be settled, so it is left out, not flagged.
    assert t.implied(dict(pc, paramValue='100', ciPctValue='95', ciLowerLimit='30', ciUpperLimit='333.33', pValue='1')) is None
    # Negative p-values are impossible; unpaired t-tests are not paired ones.
    assert t.impossible(rec(pValue='-0.05')) == ['p_below_zero'] and t.classify(rec(pValue='-0.05', paramValue='1', ciLowerLimit='0', ciUpperLimit='2'))[0] is None
    assert t.welch(dict(oparam='MEAN', odisp='Standard Deviation', statisticalMethod='Unpaired t-test',
                        meas=[dict(v='10', sd='2', n='50'), dict(v='11', sd='2', n='50')])) is not None
    assert t.welch(dict(oparam='MEAN', odisp='Standard Deviation', statisticalMethod='Paired t-test',
                        meas=[dict(v='10', sd='2', n='50'), dict(v='11', sd='2', n='50')])) is None
    # Interval that just includes zero with p = 0.04 is a mild disagreement only.
    a = rec(pValue='0.04', paramValue='1.0', ciLowerLimit='-0.05', ciUpperLimit='2.05')
    assert t.classify(a)[0] == 'side_mismatch'
    # One-sided and non-inferiority tests are out of scope.
    assert not t.clean_scope(rec(pValueComment='One-sided test')) and not t.clean_scope(rec(nonInferiorityType='NON_INFERIORITY'))
    assert t.impossible(rec(paramType='Odds Ratio (OR)', paramValue='-1.09', ciLowerLimit='-1.8', ciUpperLimit='-0.39')) == ['negative_ratio_registry_label']
    assert t.impossible(rec(pValue='81.73')) == ['p_above_one']
    assert t.impossible(rec(pValue='<1.5')) == [] and t.impossible(rec(pValue='>-0.05')) == [] and t.impossible(rec(pValue='<0.000')) == ['p_below_zero']
    assert t.impossible(dict(paramType='Odds Ratio (OR)', paramValue='-1.09', pValue='0.2')) == ['negative_ratio_registry_label']

    # Spread: SDs of 2 in two groups of 50 give a standard error of 0.4 for the difference.
    arms = [dict(g='a', v='10', sd='2', n='50'), dict(g='b', v='11', sd='2', n='50')]
    ok = rec(oparam='MEAN', odisp='Standard Deviation', meas=arms, paramValue='-1', ciLowerLimit='-1.79', ciUpperLimit='-0.21')
    assert t.spread_check(ok, 'PARALLEL')[1] == 'fits label'
    # If those "SDs" were standard errors, the interval would be about seven times wider.
    wide = dict(ok, ciLowerLimit='-6.54', ciUpperLimit='4.54')
    label, verdict, r = t.spread_check(wide, 'PARALLEL')
    assert verdict == 'fits standard error instead' and 6.5 < r < 7.5
    assert t.spread_check(wide, 'CROSSOVER') is None
    small = dict(wide, meas=[dict(m, n='12') for m in arms])
    # A difference posted in other units than the arm averages (0.6 against arms 0.05 apart) is set aside.
    units = rec(oparam='MEAN', odisp='Standard Deviation', paramValue='0.6', ciLowerLimit='0.3', ciUpperLimit='1.0',
                meas=[dict(g='a', v='0.38', sd='0.19', n='82'), dict(g='b', v='0.33', sd='0.18', n='82')])
    assert t.other_scale(units) and not t.other_scale(ok) and not t.other_scale(wide)
    assert t.spread_check(small, 'PARALLEL') is None
    # The same units problem with a difference near zero (NCT05511935): averages 0.23 apart, posted difference -2.33.
    tens = rec(oparam='MEAN', odisp='Standard Deviation', statisticalMethod='t-test, 2 sided', paramValue='-2.33', ciLowerLimit='-10.77',
               ciUpperLimit='6.11', meas=[dict(g='a', v='8.16', sd='1.90', n='51'), dict(g='b', v='7.93', sd='2.22', n='43')])
    assert t.spread_check(tens, 'PARALLEL')[1] == 'fits standard error instead' and not t.other_scale(tens) and t.power_of_ten_units(tens)
    assert not t.power_of_ten_units(ok) and not t.power_of_ten_units(wide)
    # Correct standard errors of adjusted means can sit beside a much narrower interval if the means are correlated.
    lsm = rec(oparam='LEAST_SQUARES_MEAN', odisp='Standard Error', paramValue='0', ciLowerLimit='-0.554', ciUpperLimit='0.554',
              meas=[dict(g='a', v='5', sd='2', n='100'), dict(g='b', v='5', sd='2', n='100')])
    assert t.spread_check(lsm, 'PARALLEL')[1] == 'fits standard deviation instead' and not t.independent_means(lsm)
    plain = dict(lsm, oparam='MEAN', statisticalMethod='t-test, 2 sided')
    assert t.independent_means(plain) and not t.independent_means(dict(plain, statisticalMethod='ANCOVA'))
    assert not t.independent_means(dict(plain, paramType='LS Mean Difference')) and not t.independent_means(dict(plain, statisticalMethod=None))
    # Wording that rules adjustment out must not count as adjustment, but adjusted tests stay excluded.
    for method in ('Unadjusted t-test', 't-test, no adjustment', 't-test without covariate adjustment', 't-test, not adjusted for multiplicity'):
        assert t.independent_means(dict(plain, statisticalMethod=method)), method
    for method in ('Adjusted t-test', 't-test, no further adjustment', 't-test, unadjusted p; ANCOVA model'):
        assert not t.independent_means(dict(plain, statisticalMethod=method)), method
    # Cluster designs are set aside; unequal arms give a second test.
    assert t.maybe_cluster(wide, {'title': 'A cluster-randomised trial of hand washing'}) and not t.maybe_cluster(wide, {'title': 'Drug A versus placebo'})
    assert t.arm_size_test(dict(meas=[dict(v='1', sd='0.16', n='194'), dict(v='2', sd='0.22', n='92')])) == 'se'
    assert t.arm_size_test(dict(meas=[dict(v='1', sd='2.1', n='194'), dict(v='2', sd='2.0', n='92')])) == 'sd'
    assert t.arm_size_test(dict(meas=arms)) is None
    # A positive ratio with a negative limit can be an interval computed without logs; it is counted apart.
    assert t.impossible(rec(paramType='Odds Ratio (OR)', paramValue='20.1', ciLowerLimit='-0.5', ciUpperLimit='40.7')) == ['negative_limit_registry_label']
    # A one-sample or within-group t-test is not a comparison of the two arms and is not recomputed.
    arms = dict(oparam='MEAN', odisp='Standard Deviation', meas=[dict(v='5', sd='2', n='30'), dict(v='5.2', sd='2', n='30')])
    assert t.welch(dict(arms, statisticalMethod='t-test, 2 sided')) is not None
    assert t.welch(dict(arms, statisticalMethod='One-sample t-test (within group)')) is None
    # A site-level or cluster analysis is recognised, and the main loop sets its t-test aside before recomputing.
    assert t.maybe_cluster(dict(arms, otitle='Site-level Outcomes'), {'title': ''}) and not t.maybe_cluster(dict(arms, otitle='Pain score'), {'title': ''})
    src = Path(t.__file__).read_text()
    assert src.index("t_counts['set aside: possible cluster design'] += 1") < src.index("t_counts['recomputed'] += 1")
    # A crossover study has the same people in both arms, so its t-test is not recomputed as independent samples.
    assert t.welch(dict(arms, statisticalMethod='t-test, 2 sided'), 'CROSSOVER') is None
    assert t.welch(dict(arms, statisticalMethod='t-test, 2 sided'), None) is None
    # Inclusive bounds allow their endpoint: "p >= 1" and "p ≤ 0" are possible, "p > 1" and "p < 0" are not.
    assert t.impossible(rec(pValue='>=1')) == [] and t.impossible(rec(pValue='≤ 0')) == []
    assert t.impossible(rec(pValue='>1')) == ['p_above_one'] and t.impossible(rec(pValue='<0')) == ['p_below_zero']
    # "p <= 0.05" beside a 95% interval that contains zero is not a mismatch: p may be exactly 0.05.
    edge = dict(paramValue='1.0', ciLowerLimit='-0.1', ciUpperLimit='2.1')
    assert t.classify(rec(pValue='<=0.05', **edge))[0] is None and t.classify(rec(pValue='<0.05', **edge))[0] == 'side_mismatch'
    # "concentration" and "duration" are not ratio labels; "Rate ratio" and "Ratio of means" are.
    assert t.family(dict(paramType='Prediction @ mean max concentration')) is None and t.family(dict(paramType='Mean duration')) is None
    assert t.family(dict(paramType='Rate ratio')) == 'ratio' and t.family(dict(paramType='Ratio of geometric means')) == 'ratio'
    assert t.impossible(rec(paramType='Prediction @ mean max concentration', paramValue='0.8', ciLowerLimit='-1.3', ciUpperLimit='2.9')) == []
    # A 90% interval is compared with 0.10, not 0.05.
    a90 = rec(pValue='0.0801', paramValue='1.75', ciPctValue='90', ciLowerLimit='0.105', ciUpperLimit='3.395')
    assert t.classify(a90)[0] == 'agree'
    assert t.classify(dict(a90, pValue='0.20'))[0] == 'side_mismatch'
    # A bound that does not say which side of the threshold p falls on is left out, whatever the interval does.
    spans = rec(paramValue='1.0', ciLowerLimit='-1.0', ciUpperLimit='3.0')
    assert t.classify(dict(spans, pValue='<0.10'))[0] is None and t.classify(dict(spans, pValue='>0.01'))[0] is None
    assert t.classify(dict(spans, pValue='>0.05'))[0] == 'agree' and t.classify(dict(spans, pValue='<0.05'))[0] == 'side_mismatch'
    # A slope is not on the scale of the arms' spreads, so it is not used for the spread check.
    assert t.spread_check(dict(wide, paramType='Slope'), 'PARALLEL') is None
    assert t.spread_check(dict(wide, paramType='LS Mean Difference'), 'PARALLEL')[1] == 'fits standard error instead'
    # Welch and pooled t-tests can differ a lot; both are returned so either can match the posted value.
    w = t.welch(dict(oparam='MEAN', odisp='Standard Deviation', statisticalMethod='t-test, 2 sided',
                     meas=[dict(v='0', sd='10', n='10'), dict(v='5', sd='1', n='100')]))
    assert abs(w['welch'] - 0.14842) < 1e-3 and w['pooled'] < 1e-4
    # Group sizes come from the participant denominator even when another unit is listed first.
    om = dict(classes=[dict(categories=[dict(measurements=[dict(groupId='a', value='1', spread='2')])])],
              denoms=[dict(units='Lesions', counts=[dict(groupId='a', value='500')]), dict(units='Participants', counts=[dict(groupId='a', value='50')])])
    assert f.measurements(om, ['a'])[0]['n'] == '50'
    om['denoms'] = om['denoms'][:1]
    assert f.measurements(om, ['a'])[0]['n'] is None
    print('trial_stats checks passed')


if __name__ == '__main__':
    main()
