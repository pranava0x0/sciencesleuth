"""Build docs/trial-stats.html from the results of scripts/trial_stats.py (standard library only).

    python3 scripts/trial_stats_page.py
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
E = html.escape
REPO = 'https://github.com/pranava0x0/sciencesleuth'


def n(x):
    return f'{x:,}'


def pct(k, of, d=1):
    return f'{100 * k / of:.{d}f}%'


# Earlier public work, quoted from the projects' own pages (read 22 December 2026).
PRIOR = {'spread_analyses': 292, 'spread_trials': 90, 'reverse_trials': 29, 'papers_confirm': 15, 'papers_read': 16,
         'reported': '28 October 2026', 'ours_on_their_list': 64,
         'ctg_snapshot': '17 December 2026', 'ctg_analyses': '589', 'ctg_of': '113,844', 'ctg_trials': 204,
         'unexplained_on_ctg': 22}


def histogram(bins):
    """Bars for interval SE / SE expected from a standard deviation, on a log axis from 0.1 to 100."""
    keys = [f'{b / 10:.1f}' for b in range(-10, 20)]
    vals = [bins.get(k, 0) for k in keys]
    top = max(vals) or 1
    w, h, left, base = 640, 250, 46, 200
    bw = (w - left - 10) / len(keys)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Histogram: most outcomes sit near a ratio of 1; a second, smaller group sits near 10." style="width:100%;height:auto;max-width:{w}px">']
    for i, v in enumerate(vals):
        # Square-root height keeps the small second group visible beside the tall main one.
        bh = 170 * (v / top) ** 0.5
        colour = '#b45309' if float(keys[i]) >= 0.5 else '#475569'
        out.append(f'<rect x="{left + i * bw:.1f}" y="{base - bh:.1f}" width="{bw - 1:.1f}" height="{bh:.1f}" fill="{colour}"><title>ratio {10 ** float(keys[i]):.2g} to {10 ** (float(keys[i]) + 0.1):.2g}: {v} outcomes</title></rect>')
    for tick, label in ((-1, '0.1'), (0, '1'), (1, '10'), (2, '100')):
        x = left + (tick + 1) * 10 * bw
        out.append(f'<line x1="{x:.1f}" y1="{base}" x2="{x:.1f}" y2="{base + 5}" stroke="currentColor"/><text x="{x:.1f}" y="{base + 20}" text-anchor="middle" font-size="13" fill="currentColor">{label}</text>')
    for frac in (0.01, 0.1, 0.5, 1):
        y = base - 170 * frac ** 0.5
        out.append(f'<line x1="{left - 4}" y1="{y:.1f}" x2="{left}" y2="{y:.1f}" stroke="currentColor"/><text x="{left - 7}" y="{y + 4:.1f}" text-anchor="end" font-size="12" fill="currentColor">{round(top * frac):,}</text>')
    out.append(f'<line x1="{left}" y1="{base}" x2="{w - 10}" y2="{base}" stroke="currentColor"/>')
    out.append(f'<text x="{(w + left) / 2:.0f}" y="{h - 6}" text-anchor="middle" font-size="13" fill="currentColor">Standard error implied by the interval ÷ standard error expected from the posted spread</text></svg>')
    return ''.join(out)


def link(nct):
    return f'<a href="https://clinicaltrials.gov/study/{E(nct)}?tab=results">{E(nct)}</a>'


def main():
    d = json.loads((DOCS / 'data/trial-stats.json').read_text())
    has_csv = (DOCS / 'data/trial-stats-flagged.csv').exists()
    pv, sp, imp, tt = d['p_versus_interval'], d['spread_label_check'], d['impossible_values'], d['t_test_recomputed']
    sd, se = sp['standard deviation'], sp['standard error']
    arm = d.get('spread_unequal_arm_test', {}).get('standard deviation', {})
    sd_bad, se_bad = sd.get('fits standard error instead', 0), se.get('fits standard deviation instead', 0)
    sd_trials = d['spread_flag_trials']['spread_se_posted_as_sd']
    gross, reasons = pv['gross_disagreement'], pv['gross_by_reason']
    unexplained = reasons.get('unexplained', {'analyses': 0, 'trials': 0})
    explained = gross['flagged'] - unexplained['analyses']
    neg = imp['negative_ratio_registry_label']
    lim = imp['negative_limit_registry_label']['analyses'] + imp['negative_limit_typed_label']['analyses']
    stamp = d['source'].get('api_version', {}).get('dataTimestamp', '')[:10]
    reason_rows = ''.join(f"<tr><td>{E(r[0].upper() + r[1:])}</td><td>{n(v['analyses'])}</td><td>{n(v['trials'])}</td></tr>"
                          for r, v in reasons.items())
    ex_rows = ''.join(
        f"<tr><td>{link(r['nct'])}</td><td>{E((r['outcome'] or '')[:90])}</td>"
        f"<td>{E('; '.join(f'{a['value']} ({a['spread']}), n={a['n']}' for a in r['arms']))}</td>"
        f"<td>{E(str(r['estimate']))} ({E(str(r['ci_lower']))} to {E(str(r['ci_upper']))})</td><td>{E((r['note'] or '').replace('ratio ', ''))}</td></tr>"
        for r in d['examples']['spread_se_posted_as_sd'])
    neg_rows = ''.join(
        f"<tr><td>{link(r['nct'])}</td><td>{E((r['outcome'] or '')[:90])}</td><td>{E(str(r['estimate_type']))}</td>"
        f"<td>{E(str(r['estimate']))} ({E(str(r['ci_lower']))} to {E(str(r['ci_upper']))})</td></tr>"
        for r in d['examples']['negative_ratio_registry_label'])
    title = 'Do the statistics posted on ClinicalTrials.gov agree with themselves?'
    desc = (f"Posted p-values and confidence intervals agree {pv['agree_percent']}% of the time. "
            f"But in {sd_trials} of {n(sd['trials'])} trials checked, a figure labelled standard deviation is a standard error.")
    body = f'''<p class="category">Medicine · Independent replication</p>
<h2>{title}</h2>
<p>Mostly, with one exception that matters to anyone who reuses the numbers. ClinicalTrials.gov is the United States registry where trial sponsors must post summary results. Across {n(pv['comparable_analyses'])} posted comparisons, the p-value and the confidence interval beside it tell the same story {pv['agree_percent']}% of the time. The exception is the label on the spread of each group's results: in {sd_trials} of the {n(sd['trials'])} trials where it can be tested ({pct(sd_trials, sd['trials'])}), at least one figure posted as a standard deviation is a standard error, a number several times smaller.</p>
<p>This is a check of record-keeping, not of any treatment. A flag means two posted numbers cannot both be right as labelled. It does not say which is wrong, and it is not evidence about how a trial was run. Nothing here is medical advice. Two other public projects reported both main results before this page; they are credited <a href="#prior">below</a>.</p>
<figure>{histogram(d['spread_ratio_histogram']['standard deviation'])}<figcaption>{n(sd['outcomes_checked'])} outcomes posted with a standard deviation for each group and a confidence interval for the difference. A ratio near 1 means the two agree. The orange group near 10 is what a standard error posted as a standard deviation produces. Bar heights use a square-root scale.</figcaption></figure>
<h3>Standard errors posted as standard deviations</h3>
<p>A standard deviation says how much participants differ from one another. A standard error says how precisely the group's average is known, and equals the standard deviation divided by the square root of the group size. In a group of 200 people it is about 14 times smaller. Anyone who combines trials in a meta-analysis, or converts a result to a standardised effect size, needs the standard deviation; reading a standard error as one makes the trial look far more precise and its effect far larger than it is.</p>
<p>The registry lets this be tested from inside one record. When a trial posts each group's average, spread and size together with a confidence interval for the difference between groups, the interval's width shows which kind of spread was used. Of {n(sd['outcomes_checked'])} outcomes labelled standard deviation, {n(sd['fits label'])} fit that label, {n(sd_bad)} ({pct(sd_bad, sd['outcomes_checked'])}) fit a standard error instead, and {n(sd.get('fits neither', 0))} fit neither. We make no claim about the reverse mistake, a standard deviation posted as a standard error. Most outcomes labelled standard error are averages from a statistical model, and averages from one model can be correlated, which narrows the interval even when the label is right. The registry does not post that correlation, so {n(se.get('set aside: averages may be correlated', 0))} such outcomes were left untested; {n(se.get('set aside as possibly correlated with a mismatch', 0))} of them have an interval narrow enough to raise the question. Only {n(se['outcomes_checked'])} outcomes in {n(se['trials'])} trials post plain averages with an unadjusted test, and {n(se_bad) if se_bad else 'none'} of those fit a standard deviation instead. That does not mean the mistake never happens: the first project credited <a href="#prior">below</a> lists {PRIOR['reverse_trials']} trials with this pattern and reports one whose paper confirms it.</p>
<div class="tw"><table><thead><tr><th>Trial</th><th>Outcome</th><th>Posted group average (labelled standard deviation) and size</th><th>Posted difference (interval)</th><th>Interval ÷ expected</th></tr></thead><tbody>{ex_rows}</tbody></table></div>
<p>Two things could imitate this pattern, so both were handled. Trials that randomise whole clinics, schools or villages rightly post wider intervals; {n(sd.get('set aside: possible cluster design', 0))} outcomes whose record or title suggests such a design were set aside and are not in the counts above ({n(sd.get('set aside with a mismatch', 0))} of them showed the same mismatch). And as a second test that does not use the interval at all: a standard error shrinks as a group gets larger, a standard deviation does not. Among flagged outcomes whose two groups differ in size by half or more, the spreads follow the standard-error pattern in {n(arm.get('fits standard error instead', {}).get('se', 0))} of {n(sum(arm.get('fits standard error instead', {}).values()))}; among outcomes that fit their label, in {n(arm.get('fits label', {}).get('se', 0))} of {n(sum(arm.get('fits label', {}).values()))}. A trial with an undeclared cluster design could still be flagged wrongly, so each flag is a candidate for the sponsor to check, not a confirmed error. A third imitation is a difference posted in other units than the group averages, which an earlier project found by reading one trial's paper; {n(sd.get('set aside: difference on another scale', 0))} outcomes whose posted difference is far from the difference of the posted averages were set aside for that reason, or because one factor of 10, 100 or 1,000 explains both the difference and the interval's width ({n(sd.get('set aside on another scale with a mismatch', 0))} of them showed the mismatch). Other units problems with a difference near zero can still slip through, so some flags may be wrong.</p>
<p>These eight are the largest flagged trials, one outcome each, not a hand-picked set. Many are adjusted averages from a statistical model, which software reports with a standard error; the registry form's label was left on or set to standard deviation.</p>
<h3>P-values against their own confidence intervals</h3>
<p>A 95% confidence interval that excludes "no difference" goes with a p-value below 0.05, and the reverse; a 90% interval goes with 0.10. We compared the two for every posted two-group superiority test that has both, leaving out tests described as one-sided, non-inferiority or adjusted for multiple comparisons: {n(pv['comparable_analyses'])} comparisons from {n(pv['comparable_trials'])} trials.</p>
<ul><li>{pv['agree_percent']}% agree about which side of the threshold the result falls on (0.05 for a 95% interval, 0.10 for a 90% interval).</li>
<li>{n(pv['mild_disagreement']['flagged'])} ({pv['mild_disagreement']['percent']}%) disagree mildly, within what rounding or a different test for the p-value than for the interval can produce.</li>
<li>{n(gross['flagged'])} ({gross['percent']}%), in {gross['trials']} trials, disagree grossly: the interval puts "no difference" beyond p = {d['thresholds']['interval_far_p_below']} while the posted p-value is {d['thresholds']['posted_p_at_least']} or more, or the interval comfortably contains it while the posted p-value is {d['thresholds']['posted_p_at_most']} or less.</li></ul>
<p>Reading the gross cases shows most are not contradictory statistics. {n(explained)} of the {n(gross['flagged'])} have an ordinary explanation the record itself reveals, most often a ratio posted under a label that says difference. The remaining {n(unexplained['analyses'])} come from {unexplained['trials']} trials, and one trial accounts for more than half of them. Some of those are one-sided p-values not described as such, and some have the estimate typed into the p-value field.</p>
<div class="tw"><table><thead><tr><th>Likely reason for a gross disagreement</th><th>Posted comparisons</th><th>Trials</th></tr></thead><tbody>{reason_rows}</tbody></table></div>
<h3>Values that cannot be what the label says</h3>
<p>An odds ratio, risk ratio or hazard ratio cannot be negative. {n(neg['analyses'])} posted results in {neg['trials']} trials carry one of those three registry labels with a negative estimate, which fits a difference filed under the wrong type. Another {n(imp['negative_ratio_typed_label']['analyses'])} in {imp['negative_ratio_typed_label']['trials']} trials do the same under a ratio label the sponsor typed. A further {n(lim)} results have a positive estimate and a negative interval limit. We do not count those as mislabelled: an interval worked out directly on the ratio, without taking logarithms, can run below zero. {n(imp['p_above_one']['analyses'])} posted p-values in {imp['p_above_one']['trials']} trials are greater than 1; most come from one trial that entered Bayesian probabilities as percentages.</p>
<div class="tw"><table><thead><tr><th>Trial</th><th>Outcome</th><th>Posted type</th><th>Posted estimate (interval)</th></tr></thead><tbody>{neg_rows}</tbody></table></div>
<h3 id="prior">Who found this first, and what this page adds</h3>
<p>Researchers increasingly read the registry by program rather than by eye, to build meta-analyses and to train and test software. A program takes the label at its word.</p>
<p>Neither main result here is a first. Both were published by others before this page, and we learned of them only after running our own check, so this page is an independent replication.</p>
<ul><li><strong>Standard errors posted as standard deviations.</strong> Joshua Trommel's <a href="https://github.com/nulljosh/ergot/blob/main/medicine/docs/SDSE-NOTE.md">note in the Noema project</a> (since renamed Ergot) used the same interval-width test and found {PRIOR['spread_analyses']} posted analyses in {PRIOR['spread_trials']} trials. That project also did what we did not: it read the linked papers, and {PRIOR['papers_confirm']} of the {PRIOR['papers_read']} that name the spread call it a standard error. It reported the finding to the registry's operator on {PRIOR['reported']}. Of our {sd_trials} flagged trials, {PRIOR['ours_on_their_list']} are on its published list. Its paper reading showed that one trial our first run also flagged, <a href="https://clinicaltrials.gov/study/NCT00945100?tab=results">NCT00945100</a>, has a difference posted in other units and not a mislabelled spread; the check now sets such records aside.</li>
<li><strong>P-values against their own intervals.</strong> The <a href="https://github.com/elricfd/ctgcheck">ctgcheck project</a> compared the two on a registry snapshot of {PRIOR['ctg_snapshot']} with a stricter and more careful rule than ours, and flagged {PRIOR['ctg_analyses']} of {PRIOR['ctg_of']} analyses in {PRIOR['ctg_trials']} trials. We could read only part of its list of flagged trials; {PRIOR['unexplained_on_ctg']} of our {unexplained['trials']} trials with an unexplained gross disagreement appear in that part.</li></ul>
<p>What this page adds is modest: a second, separately written count on registry data of {E(stamp)} that lands close to theirs; a test of the spread label that does not use the interval at all (group sizes); setting aside trials that randomise groups of people; and the sorting of gross p-value disagreements by likely reason. Related published work compares registry entries with journal articles, studies the distribution of posted p-values, or checks statistics inside journal articles; one <a href="https://arxiv.org/abs/2612.18692">December 2026 preprint</a> notes in passing that recomputed tests matched posted p-values 88% of the time.</p>
<details><summary>Method, counts and limits</summary><ul>
<li>Source: the <a href="https://clinicaltrials.gov/data-api/api">ClinicalTrials.gov API</a>, all {n(d['studies_with_results'])} interventional studies with posted results, registry data of {E(stamp)}. Only summary results are used; the registry holds no participant-level records. {n(d['counts']['analyses_with_p_or_interval'])} posted analyses carry a p-value or an interval.</li>
<li>Spread check: parallel-group trials, two groups of at least 30, each with a posted average and spread, and a two-sided interval for a difference. The interval's standard error is compared with the square root of (SD₁²/n₁ + SD₂²/n₂). A ratio between 0.4 and 1.6 fits the label; a ratio of 3 or more that falls between 0.6 and 1.5 when the spreads are read as standard errors is counted as a standard error. Adjusted analyses narrow intervals. Cluster designs widen them, sometimes by a lot, so records that mention clusters, clinics, practices, schools, villages, communities, households, facilities, providers or site-level analysis are set aside. Crossover trials are left out because pairing changes the arithmetic. A record is also set aside when its posted difference is more than three times the difference of the posted averages and further from it than 1.5 of the interval's standard errors, or when it equals that difference times 10, 100 or 1,000 within rounding and the interval divided by the same factor fits the label. Outcomes labelled standard error are tested only when the record posts plain means and names a test with no adjustment (a t-test, an analysis of variance or a rank test): averages from one model can be correlated, the registry does not post the correlation, and it narrows the interval. Correlation cannot create the opposite pattern, because it widens an interval by at most 1.41 times and the check needs 3. The {pct(sd_trials, sd['trials'])} applies to trials that could be tested, not to all trials.</li>
<li>P-value check: the interval is converted to a p-value with a normal approximation, on the log scale for ratios, using the limit nearer to "no difference" and the full width; both must clear the threshold. Small samples change the answer near 0.05 but not at the gross thresholds.</li>
<li>Reasons are assigned by rules on the record's own text and numbers, in the order shown in the code. "Unexplained" means no rule matched; it does not mean an error was confirmed.</li>
<li>Recomputed t-tests: for {n(tt.get('recomputed', 0))} two-sided t-tests in parallel-group trials with posted group averages, standard deviations and sizes, {n(tt.get('matches posted p', 0))} reproduce the posted p-value, {n(tt.get('matches only if the spread is a standard error', 0))} reproduce it only if the spread is read as a standard error, and {n(tt.get('matches neither', 0))} match neither, which is expected when the posted test used adjusted or paired data. Crossover trials are left out, because the same people are in both groups. So are {n(tt.get('set aside: possible cluster design', 0))} tests in trials that may have randomised clinics or sites instead of people.</li>
<li>We did not compare flagged records with the trials' published papers, and we did not contact sponsors or the registry. The earlier projects' figures are quoted from their own pages as read on 22 December 2026; the overlap with their lists is by trial identifier.</li>
<li>Trials with many posted comparisons count many times in the comparison totals; trial counts are given beside them for that reason.</li>
</ul><p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the registry download.</p>
<p><a href="data/trial-stats.json">Results file</a> · {f'<a href="data/trial-stats-flagged.csv">All {n(d["flagged_records"])} flagged records</a> · ' if has_csv else ''}<a href="{REPO}/blob/main/scripts/trial_stats_fetch.py">Download code</a> · <a href="{REPO}/blob/main/scripts/trial_stats.py">Checking code</a></p></details>
<p><a href="./">All investigations</a></p>'''
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{E(title)} — Science Sleuth</title><meta name="description" content="{E(desc)}">'
            '<link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><style>.case table{display:block;overflow-x:auto}</style>'
            '<link rel="stylesheet" href="navigation.css?v=1"></head><body><header class="site-header"><h1><a href="./">Science Sleuth</a></h1>'
            '<details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a>'
            '<a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a>'
            '<a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>'
            f'<main class="case">{body}\n</main><footer><a href="./">Science Sleuth</a><span>Registry data of {E(stamp)}</span></footer>'
            '<script src="navigation.js?v=1"></script></body></html>\n')
    (DOCS / 'trial-stats.html').write_text(page, encoding='utf-8')
    print('wrote docs/trial-stats.html', len(page))


if __name__ == '__main__':
    main()
