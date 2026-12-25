"""Compare the original notebooks with the corrected ones and write results-comparison.pdf.

Run it from a full clone, because the original version is read from the Git history:

    python -m pip install -r requirements.txt
    python comparison/build_report.py
"""
import contextlib
import io
import json
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use('Agg')
import numpy as np
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image

repo = Path(__file__).resolve().parents[1]
original = '95d7ed56d345e4a4d7bd12fece20bbbf6e56615c'  # tag original
arxiv_version = 'c74d910faa1dffde60868d0f05260b2a8b1cf5f5'  # tag v1.0


def committed(commit, path):
    """Contents of a file in an earlier commit."""
    return subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=repo)


def model(notebook):
    """Run the code cells of the cost notebook, without the plots."""
    ns = {'__name__': 'model'}
    with contextlib.redirect_stdout(io.StringIO()):
        for cell in json.loads(notebook)['cells']:
            s = ''.join(cell['source'])
            if cell['cell_type'] != 'code' or 'fig, ax = subplots()' in s:
                continue
            exec('\n'.join(l for l in s.splitlines() if not l.startswith('%')), ns)
    return ns


def survey_data(notebook):
    """Survey rates and error bars of the alpha = -1.5 figure."""
    ns = {'np': np}
    source = next(''.join(c['source']) for c in json.loads(notebook)['cells']
                  if c['cell_type'] == 'code' and 'yerr_up' in ''.join(c['source']))
    exec(source.split('fig, ax = subplots(')[0], ns)
    return ns


# Rates and designs
old = model(committed(original, 'code/cost_scaling.ipynb'))
new = model((repo / 'code/cost_scaling.ipynb').read_text())
scales, optima, tile_changes = [], [], []
for a in new['alpha']:
    boltzmann = float((1380.649 / 1830.64)**a)
    # The original equation 3 doubled the area for two polarizations: kT/(2nA)
    # instead of 2kT/(nA sqrt(2)).
    polarization = float((2 * np.sqrt(2))**a)
    factor = 365.25 * boltzmann * polarization
    scales.append({'alpha': float(a), 'day_to_year': 365.25, 'boltzmann': boltzmann,
                   'polarization': polarization, 'combined': factor})
    for kind in ['dish', 'aperture']:
        for j, freq in enumerate(new['nu']):
            area = old['Ael'] if kind == 'dish' else old['Aeff'][j]
            n0 = old['n'][j] if kind == 'dish' else old['n_array'][j]
            n1 = new['n'][j, :len(area)] if kind == 'dish' else new['n_array'][j]
            old_rates = old['frbrate'](area, freq, n0, a)
            new_rates = new['frbrate'](area, freq, n1, a)
            # The same design in both versions differs only by the scale factors.
            np.testing.assert_allclose(new['frbrate'](area, freq, n0, a) / old_rates, factor, rtol=2e-14)
            i = int(np.argmax(old_rates))
            if kind == 'dish':
                best_a, best_n, best_r = new['optimal_dish'](2000., freq, a)
            else:
                k = int(np.argmax(new_rates))
                best_a, best_n, best_r = float(area[k]), int(n1[k]), float(new_rates[k])
                tile_changes.extend(new_rates / old_rates / factor)
            optima.append({'kind': kind, 'alpha': float(a), 'frequency_MHz': float(freq),
                'before_area_m2': float(area[i]), 'before_n': int(n0[i]),
                'before_rate_as_printed': float(old_rates[i]),
                'after_area_m2': best_a, 'after_n': best_n, 'after_rate_per_year': best_r})

frequency_ratios = []
for a in new['alpha']:
    for kind in ['dish', 'aperture']:
        subset = [r for r in optima if r['kind'] == kind and r['alpha'] == a]
        for lo, hi in zip(subset[:-1], subset[1:]):
            frequency_ratios.append({'kind': kind, 'alpha': float(a), 'from_MHz': lo['frequency_MHz'],
                'to_MHz': hi['frequency_MHz'],
                'before': hi['before_rate_as_printed'] / lo['before_rate_as_printed'],
                'after': hi['after_rate_per_year'] / lo['after_rate_per_year']})

old_cutoffs = np.pi * (2.5 * old['c'] / (old['nu'] * 1e6))**2 / 0.5

# Survey rates
survey_old = survey_data(committed(original, 'code/scaley_kmb_mod.ipynb'))
survey_new = survey_data((repo / 'code/survey_rates.ipynb').read_text())
limits = survey_new['uplims']
np.testing.assert_allclose(np.asarray(survey_old['rates'])[limits], np.asarray(survey_new['rates'])[limits])


def survey_interval(survey, i):
    rate = survey['rates'][i]
    return [f"{rate:,.0f}", f"{rate - survey['yerr_low'][i]:,.0f} - {rate + survey['yerr_up'][i]:,.0f}"]


# Report
styles = getSampleStyleSheet()
ink = colors.HexColor('#17324d')
styles.add(ParagraphStyle(name='TitleCustom', fontName='Helvetica-Bold', fontSize=22,
                         leading=26, textColor=ink, spaceAfter=14))
styles.add(ParagraphStyle(name='BodyCustom', fontName='Helvetica', fontSize=10, leading=14, spaceAfter=10))
styles.add(ParagraphStyle(name='Note', fontName='Helvetica', fontSize=8.5, leading=11.5,
                         textColor=colors.HexColor('#465668'), spaceAfter=9))
styles.add(ParagraphStyle(name='SectionCustom', fontName='Helvetica-Bold', fontSize=13,
                         leading=17, textColor=ink, spaceBefore=8, spaceAfter=8))
styles.add(ParagraphStyle(name='Column', fontName='Helvetica-Bold', fontSize=10,
                         leading=13, alignment=TA_CENTER, textColor=ink, spaceAfter=6))
story = []

def p(text, style='BodyCustom'):
    return Paragraph(text, styles[style])

def add(text, style='BodyCustom'):
    story.append(p(text, style))

def table(rows, widths, size=9):
    t = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),ink), ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTNAME',(0,1),(-1,-1),'Helvetica'),
        ('FONTSIZE',(0,0),(-1,-1),size), ('LEADING',(0,0),(-1,-1),size+3),
        ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#edf2f6'),colors.white]),
        ('LINEBELOW',(0,-1),(-1,-1),0.5,colors.HexColor('#bdcbd7'))]))
    story.extend([t, Spacer(1, 10)])

def img(content, width):
    w, h = ImageReader(io.BytesIO(content)).getSize()
    return Image(io.BytesIO(content), width=width, height=width*h/w)

def image_pairs(rows):
    t = Table(rows, colWidths=[255.5,255.5], hAlign='LEFT')
    t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),
        ('RIGHTPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.append(t)

def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor('#c9d4dd'))
    canvas.line(42,36,A4[0]-42,36)
    canvas.setFont('Helvetica',8)
    canvas.setFillColor(colors.HexColor('#465668'))
    canvas.drawString(42,23,'Errata | Radio array optimization')
    canvas.drawRightString(A4[0]-42,23,str(doc.page))
    canvas.restoreState()


add('Errata<br/>Original and corrected results', 'TitleCustom')
add('The original version is tagged <b>original</b> at commit <b>95d7ed5</b>. '
    'This report shows what changed in the corrected version and how it affected the results.')
add('All numerical comparisons use 95d7ed5. It has no manuscript, so the text is compared with '
    'the arXiv version (2001.06526, tag v1.0). Its simpler processing cost gives other rates and, '
    'for alpha = -1.5 and -2, other best element sizes.', 'Note')
add('Updated 24 December 2026. A first corrected version, on the GitHub page from September to '
    'December 2026, missed the polarization factor below, so its rates were too high: '
    '2.83 times for alpha = -1, 4.76 times for '
    'alpha = -1.5 and 8 times for alpha = -2.', 'Note')
add('Main conclusion', 'SectionCustom')
add('The sampled design preferences survive, but the corrected absolute rates differ '
    'substantially. All optimized frequency-doubling ratios remain below 1/4. Dishes still '
    'beat aperture tiles at the tested slopes alpha = -1.5 and -2; the optimal aperture '
    'tile at alpha = -1 remains a single dipole.')
add('Changes in absolute scale', 'SectionCustom')
add('The notebook used a daily Parkes rate under an annual label and an incorrect '
    'Boltzmann constant. Equation 3 counted the collecting area twice because both '
    'polarizations are used (a factor of 2) and left out the noise of the second polarization '
    '(a factor of 1.41), so the correct limiting fluence is 2.83 times higher. At a fixed area, '
    'frequency and element count, the complete normalization correction gives these multipliers:')
table([['alpha','Days per year','Boltzmann factor','Polarization factor','Combined factor']] +
      [[f"{r['alpha']:g}",f"{r['day_to_year']:.2f}",f"{r['boltzmann']:.5f}",
        f"{r['polarization']:.5f}",f"{r['combined']:.5f}"]
       for r in scales], [51,105,115,125,115])
add('Changes in designs and curve shapes', 'SectionCustom')
add('The aperture-cost and budget fixes change element counts and curve shapes. '
    'After removing the scale multipliers, optimized '
    'aperture rates change by <b>-12.0% to +14.2%</b>. Dish peaks change by <b>-0.4% to +4.3%</b>. '
    'The alpha = -2, 1600 MHz dish optimum moves from the old 29.9 m<super>2</super> grid edge '
    'to <b>42.676 m<super>2</super></b>.')
add('Figure 2 and Table 1 also change', 'SectionCustom')
add('Survey uncertainties are passed as error magnitudes, the Parkes 2016 fluence threshold '
    'is consistently 4 Jy ms, and its tabulated uncertainties are corrected by a factor of '
    'ten. The corrected figure also keeps every upper-limit marker visible.', 'BodyCustom')
add('Smaller corrections in the text', 'SectionCustom')
add('The introduction gives the angular diameter of the sources as smaller than a few times '
    '10<super>-19</super> radians, not 10<super>-21</super>: light crosses 900 km in 3 ms, seen '
    'from redshift 0.03 and beyond. Section 4 said that the surveys at and below 327 MHz have '
    'much higher fluence limits than the others. It now says this only of the surveys below '
    '200 MHz, compared with most of the others. Section 7 now says that the dish rates at '
    'alpha = -1 are for the smallest area considered, 0.1 m<super>2</super>.')
add('These conclusions concern the tested frequencies, slopes and cost assumptions. '
    'They do not validate the population extrapolation or establish a preferred design '
    'for every continuous value of alpha.', 'Note')

story.append(PageBreak())
add('Optimal designs and predicted rates', 'TitleCustom')
add('<b>Before:</b> the actual numbers produced by 95d7ed5, which had incorrect annual '
    'labels and budget counts. <b>After:</b> annual rates using corrected counts. Before dish '
    'optima use the 0.1 m<super>2</super> grid ending at 29.9 m<super>2</super>; after dish '
    'optima search every affordable integer count. Aperture choices use the same discrete tiles.', 'Note')
for kind in ['dish','aperture']:
    add('Dish arrays' if kind == 'dish' else 'Aperture tiles', 'SectionCustom')
    rows = [['alpha','MHz','Old area','New area','Old n','New n','Old rate','New /yr']]
    for r in optima:
        if r['kind'] != kind:
            continue
        rows.append([f"{r['alpha']:g}",f"{r['frequency_MHz']:.0f}", f"{r['before_area_m2']:.3f}",
            f"{r['after_area_m2']:.3f}",str(r['before_n']),str(r['after_n']),
            f"{r['before_rate_as_printed']:,.2f}",f"{r['after_rate_per_year']:,.1f}"])
    table(rows,[42,40,65,65,47,47,82,123],size=8)
add('Areas are effective collecting areas in m<super>2</super>; n counts dishes or tiles. '
    'At alpha = -1 the dish calculation retains A &gt;= 0.1 m<super>2</super>. That '
    'mathematical minimum lies in the dashed small-dish extrapolation and is not a '
    'validated practical dish design.', 'Note')
add('Fixed-tile changes can be larger than changes in the optimum. Across all 117 aperture '
    'grid points and three slopes, rates divided by the normalization factors change by '
    f'{min(tile_changes):.5f} to {max(tile_changes):g} times. The 6.25 maximum is at m = 1444 for 400 and 800 MHz (A = 258.19 and '
    '64.55 m<super>2</super>, outside the displayed plot), where the corrected count is 20 '
    'instead of 8.', 'Note')

story.append(PageBreak())
add('Frequency and feasibility comparisons', 'TitleCustom')
add('Ratio of the optimized rate after doubling frequency', 'SectionCustom')
rows = [['Design','alpha','Frequency change','Before','After']]
for r in frequency_ratios:
    rows.append([r['kind'].capitalize(),f"{r['alpha']:g}",
        f"{r['from_MHz']:.0f} to {r['to_MHz']:.0f} MHz",f"{r['before']:.6f}",f"{r['after']:.6f}"])
table(rows,[90,55,156,105,105],size=9)
add('The largest absolute change is the dish alpha = -2 ratio for 800 to 1600 MHz: '
    '0.220916 to 0.231127. The aperture ratios change because the collector-cost function '
    'and budget counts change. Uniform normalization factors cancel in these ratios.', 'Note')
add('Effective area at dish diameter d = 5 wavelengths', 'SectionCustom')
table([['Frequency','Before (m^2)','After (m^2)']] +
      [[f'{f} MHz',f'{a:.6f}',f'{b:.6f}'] for f,a,b in
       zip([400,800,1600],old_cutoffs,new['dish_min_area'])], [171,170,170])
add('At aperture efficiency 0.5, effective area is 0.5 pi (2.5 lambda)<super>2</super>. '
    'The previous code divided by 0.5. Corrected line-style boundaries are one-quarter '
    'the old areas; this plotting correction does not itself change rates.', 'Note')

story.append(PageBreak())
add('Figure 1: before and after', 'TitleCustom')
add('Before panels are the images committed at 95d7ed5, using its N log N processing model. '
    'After panels are regenerated from the corrected notebook. The x range expands from '
    '0-30 to 0-60 m<super>2</super>; y limits scale by the page 1 factors. Shapes also change '
    'because aperture and budget counts are corrected.', 'Note')
rows = [[p('ORIGINAL: 95d7ed5','Column'),p('CORRECTED','Column')]]
for name in ['ratevsaeff_alpha1.png','ratevsaeff_alpha15.png','ratevsaeff_alpha2.png']:
    rows.append([img(committed(original, f'code/{name}'),250), img((repo/'paper'/name).read_bytes(),250)])
image_pairs(rows)

story.append(PageBreak())
add('Figure 2: survey rates and uncertainty', 'TitleCustom')
add('Both panels scale the cited surveys to a common 1 Jy ms threshold using alpha = -3/2. '
    'The original image comes from c74d910; its survey notebook is identical at '
    '95d7ed5.', 'Note')
image_pairs([[p('ORIGINAL','Column'),p('CORRECTED','Column')],
             [img(committed(arxiv_version, 'frbrate_alpha15.png'),250),
              img((repo/'paper/frbrate_alpha15.png').read_bytes(),250)]])
add('Examples of displayed central rates and intervals', 'SectionCustom')
rows = [['Survey','Old center','Old interval','New center','New interval']]
for i in [1,4]:
    rows.append([survey_new['surveys'][i].split(' et')[0],
        *survey_interval(survey_old, i), *survey_interval(survey_new, i)])
table(rows,[70,75,145,75,146],size=8)
add('These are scaled survey rates per sky per day, not the annual model rates on page 2. '
    'Intervals are those actually drawn from the notebook\'s central value and error magnitudes.', 'Note')
add('What the correction does', 'SectionCustom')
add('<b>Error bars:</b> Matplotlib expects distances from the central value. Supplying '
    'absolute interval endpoints made the old displayed intervals wrong; the new arrays '
    'use separately scaled positive lower and upper uncertainties.')
add('<b>Parkes 2016 / Rane:</b> changing 4.4 to the cited 4 Jy ms lowers the scaled center '
    'from 40,610 to 35,200 (13.32%). Its corrected interval is 10,400-76,800. Table 1 now '
    'gives the unscaled rate as 4400 with +5200/-3100 uncertainty, replacing +520/-310.')
add('<b>Upper limits:</b> the underlying three limit values are unchanged. Arrow lengths '
    'are now proportional to the plotted values; they are presentation choices, not '
    'statistical uncertainty intervals. The other survey centers are unchanged. The '
    'legend now sits above the axes so every limit marker remains visible.', 'BodyCustom')

add('Sources', 'SectionCustom')
add('<link href="https://academic.oup.com/mnras/article/475/2/1427/4668427" color="#174e85">Bhandari et al. (2018)</link> '
    '(daily normalization); <link href="https://doi.org/10.1093/mnras/stx2126" color="#174e85">Keane et al. (2018), equation 3</link> '
    '(radiometer equation for summed polarizations); <link href="https://academic.oup.com/mnras/article/455/2/2207/1115567" color="#174e85">Rane et al.</link> '
    '(4 Jy ms and uncertainties); <link href="https://physics.nist.gov/cuu/Constants/Table/allascii.txt" color="#174e85">NIST constants</link>; '
    '<link href="https://science.nrao.edu/opportunities/courses/era/lecture-summaries" color="#174e85">NRAO, equation 84</link> '
    '(aperture efficiency); <link href="https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.errorbar.html" color="#174e85">Matplotlib errorbar</link>.', 'Note')

pdf = repo / 'comparison/results-comparison.pdf'
doc = SimpleDocTemplate(str(pdf), pagesize=A4, rightMargin=42, leftMargin=42,
    topMargin=42, bottomMargin=48, title='Errata: original and corrected results')
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(f'Wrote {pdf} with {doc.page} pages.')
