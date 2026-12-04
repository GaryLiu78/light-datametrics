def _scale(v, vmin, vmax, pmin, pmax):
    if vmax == vmin:
        return (pmin + pmax) / 2
    return pmin + (v - vmin) / (vmax - vmin) * (pmax - pmin)

def line_chart(points, width=800, height=300, title='', x_label='', y_label='',
               color='#1f77b4', markers=None):
    if not points:
        return '<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">no data</text></svg>'
    ml, mr, mt, mb = 60, 20, 30, 40
    pw, ph = width - ml - mr, height - mt - mb
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = 0, (max(ys) * 1.1) or 1

    pts = ' '.join(
        f"{_scale(x, xmin, xmax, ml, ml + pw):.1f},"
        f"{_scale(y, ymin, ymax, mt + ph, mt):.1f}"
        for x, y in points)

    grid = ''
    for i in range(5):
        yv = ymin + (ymax - ymin) * i / 4
        py = _scale(yv, ymin, ymax, mt + ph, mt)
        grid += f'<line x1="{ml}" y1="{py:.1f}" x2="{ml + pw}" y2="{py:.1f}" stroke="#eee"/>'
        grid += (f'<text x="{ml - 5}" y="{py + 3:.1f}" text-anchor="end" '
                 f'font-size="10">{yv:.0f}</text>')

    mk = ''
    if markers:
        for x, y, _ in markers:
            cx = _scale(x, xmin, xmax, ml, ml + pw)
            cy = _scale(y, ymin, ymax, mt + ph, mt)
            mk += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="red"/>'

    return f'''<svg viewBox="0 0 {width} {height}" width="100%" xmlns="http://www.w3.org/2000/svg">
<text x="{width / 2}" y="18" text-anchor="middle" font-size="14" font-weight="bold">{title}</text>
{grid}
<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>
{mk}
<line x1="{ml}" y1="{mt + ph}" x2="{ml + pw}" y2="{mt + ph}" stroke="#333"/>
<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt + ph}" stroke="#333"/>
<text x="{ml + pw / 2}" y="{height - 8}" text-anchor="middle" font-size="12">{x_label}</text>
<text x="15" y="{mt + ph / 2}" text-anchor="middle" font-size="12"
      transform="rotate(-90 15 {mt + ph / 2})">{y_label}</text>
</svg>'''

def heatmap(matrix, row_labels, col_labels, width=900, height=400, title='',
            color_scale=('#ffffff', '#8b0000')):
    ml, mr, mt, mb = 60, 20, 40, 40
    pw, ph = width - ml - mr, height - mt - mb
    rows, cols = len(matrix), len(matrix[0]) if matrix else 0
    if rows == 0 or cols == 0:
        return '<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="20">no data</text></svg>'
    cw, ch = pw / cols, ph / rows

    flat = [v for r in matrix for v in r if v is not None]
    vmin, vmax = (min(flat), max(flat)) if flat else (0, 1)
    c1 = tuple(int(color_scale[0][i:i + 2], 16) for i in (1, 3, 5))
    c2 = tuple(int(color_scale[1][i:i + 2], 16) for i in (1, 3, 5))

    cells = ''
    for i, row in enumerate(matrix):
        for j, v in enumerate(row):
            if v is None:
                continue
            t = (v - vmin) / (vmax - vmin) if vmax > vmin else 0
            rgb = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            cells += (f'<rect x="{ml + j * cw:.1f}" y="{mt + i * ch:.1f}" '
                      f'width="{cw:.1f}" height="{ch:.1f}" fill="rgb{rgb}"/>')

    labels = ''
    for i, lab in enumerate(row_labels):
        labels += (f'<text x="{ml - 5}" y="{mt + i * ch + ch / 2:.1f}" '
                   f'text-anchor="end" font-size="10">{lab}</text>')
    for j in range(0, cols, 3):
        labels += (f'<text x="{ml + j * cw + cw / 2:.1f}" y="{mt + ph + 15}" '
                   f'text-anchor="middle" font-size="10">{col_labels[j]}</text>')

    return f'''<svg viewBox="0 0 {width} {height}" width="100%" xmlns="http://www.w3.org/2000/svg">
<text x="{width / 2}" y="20" text-anchor="middle" font-size="14" font-weight="bold">{title}</text>
{cells}
{labels}
</svg>'''
