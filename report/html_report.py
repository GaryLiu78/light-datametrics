from config import REPORTS
from report.svg_chart import line_chart, heatmap

WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

def build(stat_date, daily_rows, minute_rows, bucket_rows, baseline_rows, candidates):
    line_svg = _build_concurrency_line(stat_date, minute_rows, baseline_rows)
    heat_svg, heat_note = _build_heatmap(stat_date, bucket_rows, baseline_rows)
    rows_html = ''.join(
        f"<tr><td>{r['trigger']}</td><td>{r['peak']}</td>"
        f"<td>{r['peak_time']}</td><td>{r['avg']:.1f}</td>"
        f"<td>{r['peak_avg_ratio']:.2f}</td></tr>"
        if r['peak_avg_ratio'] is not None
        else f"<tr><td>{r['trigger_type']}</td><td>{r['peak']}</td>"
             f"<td>{r['peak_time']}</td><td>{r['avg']:.1f}</td><td>-</td></tr>"
        for r in daily_rows)

    cand_html = ''
    if candidates:
        cand_rows = ''.join(
            f"<tr><td>{c['weekday']}</td><td>{c['hour']}</td>"
            f"<td>{c['actual_value']:.1f}</td><td>{c['baseline_p95']:.1f}</td>"
            f"<td>{c['ratio']:.2f}</td><td>{c['flag']}</td></tr>"
            for c in candidates if c['flag'] != 'normal')
        if cand_rows:
            cand_html = f'''<h2>Abnormal bucket（{stat_date}）</h2>
<table><tr><th>weekday</th><th>hour</th><th>Actual</th><th>P95</th><th>Ratio</th><th>Mark</th></tr>
{cand_rows}</table>'''

    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Daily Report {stat_date}</title>
<style>
body{{font-family:sans-serif;margin:20px;max-width:1200px}}
.chart{{margin:20px 0}}
.note{{color:#666;font-size:12px;margin:4px 0}}
table{{border-collapse:collapse;margin:10px 0}}
td,th{{border:1px solid #ccc;padding:4px 8px;font-size:13px}}
th{{background:#f0f0f0}}
</style></head><body>
<h1>Daily Report {stat_date}</h1>
<div class="chart">{line_svg}</div>
<div class="chart">{heat_svg}
<div class="note">{heat_note}</div></div>
<h2>Concurrent in Total the day</h2>
<table><tr><th>trigger_type</th><th>Peak</th><th>PeakTime</th><th>Mean</th><th>Peak:Mean</th></tr>
{rows_html}</table>
{cand_html}
</body></html>'''

    REPORTS.mkdir(parents=True, exist_ok=True)
    p = REPORTS / f'report_{stat_date}.html'
    p.write_text(html, encoding='utf-8')
    return p

def _build_concurrency_line(stat_date, minute_rows, baseline_rows):
    if not minute_rows:
        return '<p>No concurrent data the day </p>'
    cur_pts = [(i, r['concurrency']) for i, r in enumerate(minute_rows)]
    baseline_pts = []
    if baseline_rows:
        by_hour = {}
        for r in baseline_rows:
            by_hour.setdefault(r['hour'], []).append(r['p95'])
        hour_p95 = {h: sum(v) / len(v) for h, v in by_hour.items()}
        total_minutes = len(minute_rows)
        for i in range(total_minutes):
            h = minute_rows[i]['minute'][11:13]  # 'HH'
            try:
                h_int = int(h)
            except ValueError:
                continue
            if h_int in hour_p95:
                baseline_pts.append((i, hour_p95[h_int]))

    svg = line_chart(cur_pts, title=f'Concurrency {stat_date}',
                     x_label='Minute', y_label='Concurrency', color='#1f77b4')
    if baseline_pts:
        svg = _inject_second_line(svg, baseline_pts, color='#999')
        note = 'Blue=Concurrency，Gray=Baseline P95（per Hour）'
    else:
        note = 'Blue=Concurrency；No baseline，visible after running baseline'
    return svg + f'<div class="note">{note}</div>'

def _inject_second_line(svg, points, color='#999'):
    ml, mr, mt, mb, width, height = 60, 20, 30, 40, 800, 300
    pw, ph = width - ml - mr, height - mt - mb
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = 0, (max(ys) * 1.1) or 1
    def sx(v): return ml + (v - xmin) / (xmax - xmin) * pw if xmax > xmin else ml + pw / 2
    def sy(v): return mt + ph - (v - ymin) / (ymax - ymin) * ph if ymax > ymin else mt + ph / 2
    pts = ' '.join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in points)
    poly = f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5" stroke-dasharray="4,3"/>'
    return svg.replace('</svg>', poly + '</svg>')

def _build_heatmap(stat_date, bucket_rows, baseline_rows):
    mat = [[None] * 24 for _ in range(7)]
    if baseline_rows:
        for r in baseline_rows:
            mat[r['weekday']][r['hour']] = r['p95']
        title = f'7×24 concurrency P95 heat {stat_date}'
        note = 'Color deep light=Baseline P95 High low'
    elif bucket_rows:
        for r in bucket_rows:
            mat[r['weekday']][r['hour']] = r['value']
        title = f'The day 7×24 Concurrency {stat_date}（Baseline not generated）'
        note = 'Color deep light=Max concurrency day timeslot；switch to P95 after Baseline generated'
    else:
        return '<p>No heat</p>', ''
    return heatmap(mat, WEEKDAYS, [str(h) for h in range(24)], title=title), note
