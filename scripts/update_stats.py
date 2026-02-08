import json
import os
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

START = '<!-- STATS:START -->'
END = '<!-- STATS:END -->'
WORK_START = '<!-- WORK:START -->'
WORK_END = '<!-- WORK:END -->'
TIMEZONE = ZoneInfo('Europe/Amsterdam')
# Manually counted commits from (GitLab), added to the counts.
MANUAL = dict(Evening=1920, Night=1920)
# Case-study cards rendered above the written case studies.
PROJECTS = [
    dict(index='01', icon='cart', title='Rofraline',
         subtitle='Sports-field equipment & line marking · e-commerce · Full-stack build',
         summary='Replatformed a twenty-year-old WooCommerce shop to a modular monorepo, one reversible module at a time.',
         metrics=['~1,500 SKUs', '6.1k customers', '22.3k orders'],
         stack='TypeScript · Next.js · Node on Cloud Run · PostgreSQL · Mollie · Firebase'),
    dict(index='02', icon='truck', title='Terso Market',
         subtitle='B2B food wholesale (horeca) · Solo build: architecture, backend, three frontends',
         summary='Replaced manual order and route planning with one validated, audited backend serving three live apps.',
         metrics=['3 live apps', '~40 Cloud Functions', '5 delivery routes in NL/BE/DE'],
         stack='React 19 · TypeScript · Firebase · Google Maps Platform'),
    dict(index='03', icon='document', title='Goedrecht Advocaten',
         subtitle='Legal services (SMB & private clients) · Design & build: architecture, content model, migration',
         summary='Replaced a drifting WordPress site with one typed content layer that generates page, card, sitemap and JSON-LD.',
         metrics=['19 prerendered pages', '8 articles', '16 legacy redirects'],
         stack='Next.js 16 · React 19 · TypeScript · Tailwind v4 · Firebase Hosting'),
]
# 24x24 stroke glyphs, drawn once per card.
ICONS = {
    'cart': ['M3 4.5h2l2.2 9.4a1.6 1.6 0 0 0 1.6 1.3h7.6a1.6 1.6 0 0 0 1.6-1.2L20 7.5H5.6',
             'M9.5 19.2a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8',
             'M17.5 19.2a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8'],
    'truck': ['M2.5 6.5h10v9h-10z', 'M12.5 9.5h3.5l3.5 3.3v2.7h-7z',
              'M6.5 18.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3',
              'M16.5 18.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3'],
    'document': ['M6 3.5h7.5L18 8v12.5H6z', 'M13.5 3.5V8H18', 'M9 13h6', 'M9 16.5h4.5'],
}
README = Path(__file__).resolve().parents[1] / 'README.md'


def pages(path, **params):
    url = f'https://api.github.com{path}?{urlencode(dict(params, per_page=100))}'
    while url:
        request = Request(url, headers={
            'Authorization': f'Bearer {os.environ["GH_TOKEN"]}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
        })
        with urlopen(request, timeout=30) as response:
            data = json.load(response)
            if not isinstance(data, list):
                raise ValueError('Expected a list from GitHub')
            link = response.headers.get('Link', '')
        yield from data
        url = next((part.split(';')[0].strip()[1:-1]
                    for part in link.split(',') if 'rel="next"' in part), None)


def collect(username):
    counts = dict(Daytime=0, Evening=0, Night=0)
    seen = set()
    for repo in pages('/user/repos', affiliation='owner', visibility='all'):
        if repo['fork'] or repo['owner']['login'].lower() != username.lower():
            continue
        try:
            for commit in pages(f'/repos/{repo["full_name"]}/commits',
                                author=username, sha=repo['default_branch']):
                author = commit.get('author') or {}
                if author.get('login', '').lower() != username.lower():
                    continue
                if commit['sha'] in seen:
                    continue
                seen.add(commit['sha'])
                moment = datetime.fromisoformat(commit['commit']['author']['date']).astimezone(TIMEZONE)
                period = 'Night' if moment.hour < 6 else 'Daytime' if moment.hour < 18 else 'Evening'
                counts[period] += 1
        except HTTPError as error:
            if error.code != 409:
                raise
    for period, count in MANUAL.items():
        counts[period] += count
    return counts


def render(counts):
    total = sum(counts.values())
    # Allocate rounding differences to the largest remainders.
    units = {key: count * 10000 // total if total else 0 for key, count in counts.items()}
    if total:
        order = sorted(counts, key=lambda key: counts[key] * 10000 % total, reverse=True)
        for key in order[:10000 - sum(units.values())]:
            units[key] += 1
    for theme in ('light', 'dark'):
        dark = theme == 'dark'
        bg, fg, empty, green = (
            ('#161b22', '#e6edf3', '#30363d', '#3fb950') if dark else
            ('#f6f8fa', '#1f2328', '#d0d7de', '#1a7f37')
        )
        width, height = 520, 166
        left, right = 20, width - 20
        bar_x, gap, size = 128, 3, 9
        lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Development activity">',
                 f'<rect width="{width}" height="{height}" rx="10" fill="{bg}"/>',
                 '<g font-family="Arial, sans-serif" font-size="14">']
        for i, (label, count) in enumerate(counts.items()):
            y = 32 + i * 32
            filled = round(20 * count / total) if total else 0
            lines.extend([
                f'<text x="{left}" y="{y}" fill="{fg}">{label}</text>',
                f'<text x="{right}" y="{y}" fill="{fg}" text-anchor="end">{units[label]/100:.2f}%</text>',
            ])
            for j in range(20):
                color = green if j < filled else empty
                lines.append(f'<rect x="{bar_x+j*(size+gap)}" y="{y-size}" width="{size}" height="{size}" fill="{color}"/>')
        lines.extend([f'<path d="M{left} 114 H{right}" stroke="{empty}"/>',
                      f'<text x="{left}" y="140" fill="{fg}">Total</text>',
                      f'<text x="{right}" y="140" fill="{fg}" text-anchor="end">{total:,} commits</text>',
                      '</g></svg>'])
        path = README.parent / 'assets' / f'activity-{theme}.svg'
        path.parent.mkdir(exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return '\n'.join([
        '<picture>',
        '  <source media="(prefers-color-scheme: dark)" srcset="assets/activity-dark.svg">',
        '  <img alt="Development activity" src="assets/activity-light.svg">',
        '</picture>', '',
        '<sub>Public and private repositories and GitLab counts · Default branches · Europe/Amsterdam</sub>',
    ])


def render_work(projects):
    width, gap, height = 880, 16, 172
    total_height = len(projects) * height + max(len(projects) - 1, 0) * gap
    for theme in ('light', 'dark'):
        dark = theme == 'dark'
        bg, fg, muted, border, accent, chip = (
            ('#161b22', '#e6edf3', '#9198a1', '#30363d', '#3fb950', '#16281b') if dark else
            ('#f6f8fa', '#1f2328', '#59636e', '#d0d7de', '#1a7f37', '#e7f3ea')
        )
        lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{total_height}" viewBox="0 0 {width} {total_height}" role="img" aria-label="Selected work">',
                 '<g font-family="Arial, sans-serif">']
        for i, project in enumerate(projects):
            lines.append(f'<g transform="translate(0 {i * (height + gap)})">')
            lines.extend([
                f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{bg}" stroke="{border}"/>',
                f'<rect x="24" y="26" width="44" height="44" rx="12" fill="{accent}" fill-opacity="0.10"/>',
            ])
            for path in ICONS[project['icon']]:
                lines.append(f'<path d="{path}" transform="translate(34 36)" fill="none" stroke="{accent}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
            lines.extend([
                f'<text x="88" y="46" font-size="16" font-weight="600" fill="{fg}">{escape(project["title"])}</text>',
                f'<text x="88" y="66" font-size="12" fill="{muted}">{escape(project["subtitle"])}</text>',
                f'<text x="88" y="90" font-size="12.5" fill="{fg}">{escape(project["summary"])}</text>',
                f'<text x="{width - 24}" y="58" font-size="34" font-weight="600" fill="{muted}" fill-opacity="0.30" text-anchor="end">{project["index"]}</text>',
            ])
            x = 88
            for metric in project['metrics']:
                chip_width = round(6.6 * len(metric)) + 24
                lines.extend([
                    f'<rect x="{x}" y="104" width="{chip_width}" height="24" rx="12" fill="{chip}"/>',
                    f'<text x="{x + 12}" y="120" font-size="11" fill="{accent}">{escape(metric)}</text>',
                ])
                x += chip_width + 8
            lines.extend([
                f'<text x="88" y="150" font-size="11" fill="{muted}">{escape(project["stack"])}</text>',
                '</g>',
            ])
        lines.append('</g></svg>')
        path = README.parent / 'assets' / f'work-{theme}.svg'
        path.parent.mkdir(exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    titles = ', '.join(project['title'] for project in projects)
    return '\n'.join([
        '<picture>',
        '  <source media="(prefers-color-scheme: dark)" srcset="assets/work-dark.svg">',
        f'  <img alt="Selected work: {escape(titles)}" src="assets/work-light.svg">',
        '</picture>', '',
        '<sub>Code and client names stay private. More detail on request.</sub>',
    ])


def update_block(text, content, start, end):
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise ValueError(f'Expected one ordered {start} block in README.md')
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return f'{before}{start}\n{content}\n{end}{after}'


def update_readme(stats, work):
    text = README.read_text(encoding='utf-8')
    updated = update_block(text, stats, START, END)
    updated = update_block(updated, work, WORK_START, WORK_END)
    if updated != text:
        README.write_text(updated, encoding='utf-8')


if __name__ == '__main__':
    update_readme(render(collect(os.environ['GH_USERNAME'])), render_work(PROJECTS))
