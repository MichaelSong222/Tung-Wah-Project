import os
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUTPUT_PATH = os.path.join(
    PROJECT_ROOT,
    'output',
    'pdf',
    'Tung_Wah_Pose_Elbow_Update_Summary_2026-08-19.pdf',
)

FONT_PATHS = [
    '/Library/Fonts/Arial Unicode.ttf',
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
]


def register_fonts():
    for path in FONT_PATHS:
        if os.path.isfile(path):
            pdfmetrics.registerFont(TTFont('ReportUnicode', path))
            return 'ReportUnicode'
    raise FileNotFoundError('Arial Unicode font was not found')


FONT = register_fonts()
PAGE_WIDTH, PAGE_HEIGHT = A4
NAVY = colors.HexColor('#15324B')
BLUE = colors.HexColor('#2B6F9C')
TEAL = colors.HexColor('#2A8C82')
LIGHT_BLUE = colors.HexColor('#EAF3F8')
LIGHT_TEAL = colors.HexColor('#EAF6F3')
LIGHT_GRAY = colors.HexColor('#F4F6F8')
DARK_GRAY = colors.HexColor('#334155')
MUTED = colors.HexColor('#64748B')
RED = colors.HexColor('#A63D40')


class ReportDocTemplate(BaseDocTemplate):
    def __init__(self, filename):
        super().__init__(
            filename,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title='Tung Wah Pose Elbow Update Summary',
            author='Tung Wah Project Engineering Update',
            subject='MediaPipe Pose elbow wrist ROM update and verification summary',
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id='normal',
        )
        self.addPageTemplates(PageTemplate(id='report', frames=frame, onPageEnd=draw_page))


def draw_page(canvas, doc):
    canvas.saveState()
    if doc.page > 1:
        canvas.setStrokeColor(colors.HexColor('#D7DEE5'))
        canvas.line(18 * mm, PAGE_HEIGHT - 13 * mm, PAGE_WIDTH - 18 * mm, PAGE_HEIGHT - 13 * mm)
        canvas.setFont(FONT, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, PAGE_HEIGHT - 10 * mm, 'Tung Wah Typing Capture - Pose Elbow Update')
        canvas.drawRightString(PAGE_WIDTH - 18 * mm, 10 * mm, f'Page {doc.page}')
    canvas.restoreState()


styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    name='CoverTitleCN',
    fontName=FONT,
    fontSize=25,
    leading=34,
    textColor=colors.white,
    alignment=TA_LEFT,
    spaceAfter=8,
))
styles.add(ParagraphStyle(
    name='CoverSub',
    fontName=FONT,
    fontSize=12,
    leading=19,
    textColor=colors.HexColor('#D7E7F2'),
))
styles.add(ParagraphStyle(
    name='H1CN',
    fontName=FONT,
    fontSize=17,
    leading=23,
    textColor=NAVY,
    spaceBefore=8,
    spaceAfter=8,
))
styles.add(ParagraphStyle(
    name='H2CN',
    fontName=FONT,
    fontSize=12.5,
    leading=18,
    textColor=BLUE,
    spaceBefore=6,
    spaceAfter=5,
))
styles.add(ParagraphStyle(
    name='BodyCN',
    fontName=FONT,
    fontSize=9.6,
    leading=15.2,
    textColor=DARK_GRAY,
    spaceAfter=5,
))
styles.add(ParagraphStyle(
    name='SmallCN',
    fontName=FONT,
    fontSize=8.2,
    leading=12.5,
    textColor=DARK_GRAY,
))
styles.add(ParagraphStyle(
    name='TableHeader',
    parent=styles['SmallCN'],
    textColor=colors.white,
))
styles.add(ParagraphStyle(
    name='CalloutCN',
    fontName=FONT,
    fontSize=10,
    leading=15.5,
    textColor=NAVY,
    leftIndent=7,
    rightIndent=7,
    spaceBefore=4,
    spaceAfter=4,
))
styles.add(ParagraphStyle(
    name='CodeCN',
    fontName='Courier',
    fontSize=8,
    leading=12,
    textColor=colors.HexColor('#E2E8F0'),
))


def p(text, style='BodyCN'):
    return Paragraph(text, styles[style])


def bullet(text):
    return Paragraph(f'• {text}', ParagraphStyle(
        name=f'bullet-{hash(text)}',
        parent=styles['BodyCN'],
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=3,
    ))


def section_title(number, title):
    data = [[p(number, 'TableHeader'), p(title, 'H1CN')]]
    table = Table(data, colWidths=[12 * mm, 150 * mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, 0), TEAL),
        ('TEXTCOLOR', (0, 0), (0, 0), colors.white),
        ('ALIGN', (0, 0), (0, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (0, 0), 4),
        ('RIGHTPADDING', (0, 0), (0, 0), 4),
        ('TOPPADDING', (0, 0), (0, 0), 5),
        ('BOTTOMPADDING', (0, 0), (0, 0), 5),
        ('LEFTPADDING', (1, 0), (1, 0), 8),
        ('BOTTOMPADDING', (1, 0), (1, 0), 0),
        ('TOPPADDING', (1, 0), (1, 0), 0),
    ]))
    return table


def status_box(title, text, color=TEAL, background=LIGHT_TEAL):
    table = Table([[p(title, 'H2CN'), p(text, 'CalloutCN')]], colWidths=[34 * mm, 128 * mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), background),
        ('BOX', (0, 0), (-1, -1), 0.7, color),
        ('LINEBEFORE', (0, 0), (0, -1), 4, color),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    return table


def standard_table(rows, widths, header=True):
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0, hAlign='LEFT')
    style = [
        ('FONTNAME', (0, 0), (-1, -1), FONT),
        ('FONTSIZE', (0, 0), (-1, -1), 8.1),
        ('LEADING', (0, 0), (-1, -1), 11.5),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
    ]
    if header:
        style.extend([
            ('BACKGROUND', (0, 0), (-1, 0), NAVY),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ])
    table.setStyle(TableStyle(style))
    return table


def build_story():
    story = []

    cover = Table([
        [p('Tung Wah Typing Capture', 'CoverSub')],
        [p('MediaPipe Pose Elbow<br/>Update Summary', 'CoverTitleCN')],
        [p('Wrist ROM reference correction, bilateral sign alignment,<br/>and verification results', 'CoverSub')],
        [Spacer(1, 18 * mm)],
        [p('Version date: 19 August 2026<br/>Status: implementation complete and automated checks passed<br/>Remaining validation: on-site trial with two calibrated cameras', 'CoverSub')],
    ], colWidths=[PAGE_WIDTH - 36 * mm], rowHeights=[12 * mm, 42 * mm, 24 * mm, 22 * mm, 34 * mm])
    cover.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), NAVY),
        ('LEFTPADDING', (0, 0), (-1, -1), 16 * mm),
        ('RIGHTPADDING', (0, 0), (-1, -1), 16 * mm),
        ('TOPPADDING', (0, 0), (-1, -1), 5 * mm),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5 * mm),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEBELOW', (0, 0), (0, 0), 1.5, TEAL),
    ]))
    story.extend([cover, Spacer(1, 8 * mm)])
    story.append(status_box(
        'Outcome',
        'The virtual forearm point has been removed. Wrist ROM is now calculated from a validated MediaPipe Pose elbow, and both hands use the same anatomical sign convention.',
    ))
    story.append(PageBreak())

    story.extend([
        section_title('01', 'Problem and Root Cause'),
        p('The previous system estimated a forearm point by extending landmarks from the hand. Because this point moved with the hand, it was not an independent forearm reference. Wrist flexion and extension therefore remained close to 0°.'),
        p('The left deviation result was also mirrored by an additional left-hand sign inversion. This made equivalent left and right movements receive opposite labels.'),
        status_box(
            'Correction',
            'Use the observed elbow as the forearm reference. If a reliable elbow is unavailable, report wrist ROM as N/A instead of a false 0°.',
            color=BLUE,
            background=LIGHT_BLUE,
        ),
        Spacer(1, 5 * mm),
        section_title('02', 'Updated Processing and Quality Control'),
    ])

    flow_rows = [[
        p('Camera 0 / Camera 1', 'SmallCN'),
        p('Hands + Pose', 'SmallCN'),
        p('2D wrist-elbow QC', 'SmallCN'),
        p('3D triangulation', 'SmallCN'),
        p('Wrist angles / N/A', 'SmallCN'),
    ]]
    flow = Table(flow_rows, colWidths=[31 * mm, 29 * mm, 36 * mm, 32 * mm, 34 * mm])
    flow.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BLUE),
        ('BOX', (0, 0), (-1, -1), 0.7, BLUE),
        ('INNERGRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#A8C6D8')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
    ]))
    story.extend([
        flow,
        Spacer(1, 3 * mm),
        bullet('Each camera runs MediaPipe Hands and the lightweight MediaPipe Pose model.'),
        bullet('Elbow and Pose wrist visibility must be at least 0.5 and both points must remain inside the image.'),
        bullet('Pose wrist must agree with the corresponding hand wrist to prevent incorrect hand-body association.'),
        bullet('The two elbow observations are triangulated, with a maximum reprojection error of 12 px.'),
        bullet('If elbow quality control fails, finger results remain available but wrist ROM is reported as N/A.'),
        bullet('Capture resolution must match the resolution used for camera calibration.'),
    ])
    story.append(PageBreak())

    story.extend([
        section_title('03', 'Wrist Angle Definitions'),
        p('The calculation uses the 3D Pose elbow together with the hand wrist, middle MCP, index MCP, and pinky MCP landmarks.'),
        KeepTogether([
            p('Local coordinate axes', 'H2CN'),
            standard_table([
                [p('Axis', 'TableHeader'), p('Definition', 'TableHeader'), p('Meaning', 'TableHeader')],
                [p('forearm_axis', 'SmallCN'), p('normalize(wrist - elbow)', 'SmallCN'), p('Forearm longitudinal axis', 'SmallCN')],
                [p('hand_axis', 'SmallCN'), p('normalize(middle MCP - wrist)', 'SmallCN'), p('Hand longitudinal axis', 'SmallCN')],
                [p('radial_axis', 'SmallCN'), p('project(index MCP - pinky MCP)', 'SmallCN'), p('Ulnar-to-radial direction for both hands', 'SmallCN')],
                [p('palm_normal', 'SmallCN'), p('cross(radial_axis, hand_axis)', 'SmallCN'), p('Palm normal used for flexion/extension', 'SmallCN')],
            ], [32 * mm, 58 * mm, 72 * mm]),
        ]),
        Spacer(1, 4 * mm),
        p('Output sign convention', 'H2CN'),
        standard_table([
            [p('Motion', 'TableHeader'), p('Positive', 'TableHeader'), p('Negative', 'TableHeader'), p('Bilateral rule', 'TableHeader')],
            [p('Flexion / extension', 'SmallCN'), p('Flexion', 'SmallCN'), p('Extension', 'SmallCN'), p('Same convention for both hands', 'SmallCN')],
            [p('Radial / ulnar deviation', 'SmallCN'), p('Radial', 'SmallCN'), p('Ulnar', 'SmallCN'), p('No additional left-hand inversion', 'SmallCN')],
        ], [42 * mm, 34 * mm, 36 * mm, 50 * mm]),
        Spacer(1, 4 * mm),
        status_box(
            'Direction fix',
            'Synthetic 15° movements produced the expected magnitude and sign for radial, ulnar, flexion, and extension on both hands.',
        ),
    ])
    story.append(PageBreak())

    story.extend([
        Spacer(1, 4 * mm),
        section_title('04', 'Key Code Changes'),
        standard_table([
            [p('Area', 'TableHeader'), p('Change', 'TableHeader')],
            [p('Camera processing', 'SmallCN'), p('Added Pose elbow/wrist detection and calibration-resolution checks.', 'SmallCN')],
            [p('Elbow quality control', 'SmallCN'), p('Added visibility, image-boundary, hand-association, and reprojection checks.', 'SmallCN')],
            [p('Wrist kinematics', 'SmallCN'), p('Removed the virtual forearm point and implemented elbow-based anatomical axes.', 'SmallCN')],
            [p('Data export', 'SmallCN'), p('Added 3D elbow and forearm midpoint fields; missing wrist values remain N/A.', 'SmallCN')],
            [p('User interface', 'SmallCN'), p('Displays the elbow, wrist-elbow segment, and actual forearm midpoint.', 'SmallCN')],
            [p('Regression tests', 'SmallCN'), p('Added 10 tests for bilateral signs, Pose QC, triangulation, schema, and resolution.', 'SmallCN')],
        ], [49 * mm, 113 * mm]),
        Spacer(1, 7 * mm),
        section_title('05', 'Verification Results'),
        standard_table([
            [p('Check', 'TableHeader'), p('Result', 'TableHeader'), p('Evidence', 'TableHeader')],
            [p('Python compilation', 'SmallCN'), p('PASS', 'SmallCN'), p('All modified modules and tests compiled successfully.', 'SmallCN')],
            [p('Automated tests', 'SmallCN'), p('10/10 PASS', 'SmallCN'), p('Executed in the typing_capture Python 3.11 environment.', 'SmallCN')],
            [p('Bilateral deviation', 'SmallCN'), p('PASS', 'SmallCN'), p('Radial +15° and ulnar -15° for both hands.', 'SmallCN')],
            [p('Bilateral flexion/extension', 'SmallCN'), p('PASS', 'SmallCN'), p('Flexion +15° and extension -15° for both hands.', 'SmallCN')],
            [p('Missing elbow behavior', 'SmallCN'), p('PASS', 'SmallCN'), p('Wrist outputs are omitted and displayed as N/A.', 'SmallCN')],
            [p('Pose and triangulation QC', 'SmallCN'), p('PASS', 'SmallCN'), p('Invalid visibility, association, bounds, and reprojection cases were rejected.', 'SmallCN')],
            [p('Hands + Pose initialization', 'SmallCN'), p('PASS', 'SmallCN'), p('Both detectors initialized and closed successfully on Apple M5.', 'SmallCN')],
            [p('Live dual-camera participant trial', 'SmallCN'), p('PENDING', 'SmallCN'), p('Requires two calibrated cameras and a participant with both elbows visible.', 'SmallCN')],
        ], [47 * mm, 27 * mm, 88 * mm]),
        Spacer(1, 5 * mm),
        status_box(
            'Evidence limit',
            'The algorithm, sign convention, and fail-closed behavior are verified. Elbow detection rate, 3D jitter, angle accuracy, and typing FPS still require measurement on the client hardware.',
            color=RED,
            background=colors.HexColor('#FCEEEE'),
        ),
    ])
    return story


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    document = ReportDocTemplate(OUTPUT_PATH)
    document.build(build_story())
    print(OUTPUT_PATH)


if __name__ == '__main__':
    main()
