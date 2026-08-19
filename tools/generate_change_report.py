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
        self.addPageTemplates(PageTemplate(id='report', frames=frame, onPage=draw_page))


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
    data = [[p(number, 'SmallCN'), p(title, 'H1CN')]]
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
        [p('MediaPipe Pose Elbow<br/>腕关节 ROM 修改汇总', 'CoverTitleCN')],
        [p('Forearm reference redesign, left/right sign correction,<br/>quality-control gates and verification evidence', 'CoverSub')],
        [Spacer(1, 18 * mm)],
        [p('版本日期：2026-08-19<br/>目标仓库：MichaelSong222/Tung-Wah-Project<br/>状态：代码实现完成，自动化验证通过，待客户双摄现场验证', 'CoverSub')],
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
        '交付结论',
        '原来的虚拟 forearm point 已从 wrist angle 计算路径移除。系统现在只在两个相机均取得合格 Pose elbow 后计算 wrist ROM；左、右手使用同一 anatomical radial convention，不再额外翻转左手 deviation。',
    ))
    story.append(PageBreak())

    story.extend([
        section_title('01', '问题根因与修复边界'),
        p('原实现使用 MediaPipe Hands 的 wrist、index MCP 和 pinky MCP 反向外推一个虚拟前臂点。该点由手掌本身生成，会跟随手掌旋转，因此不能作为独立前臂参考。对 wrist flexion/extension 而言，两条投影向量在代数上重合，结果被锁定为接近 0°。'),
        p('历史三组 trial 的 3951 帧复算结果显示，左右 wrist flexion/extension 的最大绝对值约为 1.48×10^-6°，属于浮点误差。相同数据还持续表现为 Right Ulnar 与 Left Radial 的镜像分类，证实额外左手符号翻转造成了方向不一致。'),
        status_box(
            '修复原则',
            '前臂参考必须来自手掌之外的观测点。本版本选择 MediaPipe Pose elbow；看不到 elbow 时，wrist 结果为 N/A，而不是 0°。',
            color=BLUE,
            background=LIGHT_BLUE,
        ),
        Spacer(1, 4 * mm),
        p('本次没有把历史 trial 重新标记为有效 wrist ROM，因为旧数据没有真实 elbow 3D。旧 wrist 数值不应被用于验证新算法。'),
        Spacer(1, 4 * mm),
        section_title('02', '新数据流与质量控制'),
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
        bullet('每个相机线程同时运行 MediaPipe Hands 与轻量级 MediaPipe Pose；Pose 输入缩放到 640×360，以降低双摄实时负载。'),
        bullet('Pose elbow 与 Pose wrist 的 visibility 均需达到 0.5；点必须位于图像范围内。'),
        bullet('Pose wrist 必须与对应 Hand landmark 0 足够接近，防止左右手或人体点错误关联。'),
        bullet('两个相机的 elbow 通过既有标定矩阵三角测量，并要求最大 reprojection error 不超过 12 px。'),
        bullet('任意 QC 失败时仍可保留 finger kinematics，但不会写入 wrist angle key；最终 CSV 显示 N/A。'),
        bullet('实时采集分辨率现在读取 calibration_settings.yaml；若实际分辨率与标定不一致，立即停止该相机。'),
    ])
    story.append(PageBreak())

    story.extend([
        section_title('03', '腕关节角度与左右侧符号定义'),
        p('新公式使用四个真实 3D 要素：Pose elbow、Hand wrist (0)、middle MCP (9)、index MCP (5) 与 pinky MCP (17)。'),
        KeepTogether([
            p('局部轴定义', 'H2CN'),
            standard_table([
                [p('轴', 'SmallCN'), p('定义', 'SmallCN'), p('解剖意义', 'SmallCN')],
                [p('forearm_axis', 'SmallCN'), p('normalize(wrist - elbow)', 'SmallCN'), p('近端到远端的前臂纵轴', 'SmallCN')],
                [p('hand_axis', 'SmallCN'), p('normalize(middle_MCP - wrist)', 'SmallCN'), p('手掌纵轴', 'SmallCN')],
                [p('radial_axis', 'SmallCN'), p('project(index_MCP - pinky_MCP)', 'SmallCN'), p('尺侧指向桡侧；两只手均使用同一解剖定义', 'SmallCN')],
                [p('palm_normal', 'SmallCN'), p('cross(radial_axis, hand_axis)', 'SmallCN'), p('用于 flexion / extension 的掌面法向；左手只在法向构造中处理镜像', 'SmallCN')],
            ], [32 * mm, 58 * mm, 72 * mm]),
        ]),
        Spacer(1, 4 * mm),
        p('输出约定', 'H2CN'),
        standard_table([
            [p('轴', 'SmallCN'), p('正值', 'SmallCN'), p('负值', 'SmallCN'), p('左右手一致性', 'SmallCN')],
            [p('Wrist Flexion/Extension', 'SmallCN'), p('Flexion', 'SmallCN'), p('Extension', 'SmallCN'), p('合成左右手测试通过', 'SmallCN')],
            [p('Wrist Radial/Ulnar', 'SmallCN'), p('Radial deviation', 'SmallCN'), p('Ulnar deviation', 'SmallCN'), p('不再使用 Left=-1 的额外翻转', 'SmallCN')],
        ], [42 * mm, 34 * mm, 36 * mm, 50 * mm]),
        Spacer(1, 4 * mm),
        status_box(
            '方向修复',
            '对左右手各构造 15° radial、15° ulnar、15° flexion 和 15° extension。新公式均得到预期符号与幅值，消除了客户报告的左侧 deviation 反转。',
        ),
        Spacer(1, 5 * mm),
        section_title('04', '修改文件汇总'),
    ])

    file_rows = [
        [p('文件', 'SmallCN'), p('主要修改', 'SmallCN')],
        [p('PY File/camera_thread.py', 'SmallCN'), p('新增 Pose elbow/wrist；绘制上肢参考；读取标定分辨率并检查实际采集分辨率。', 'SmallCN')],
        [p('PY File/pose_elbow.py', 'SmallCN'), p('新增可见性、图像范围与 Pose wrist-Hand wrist 关联 QC。', 'SmallCN')],
        [p('PY File/main.py', 'SmallCN'), p('双摄 elbow 融合、reprojection gate、真实 midpoint、缺 elbow 时 fail-closed。', 'SmallCN')],
        [p('PY File/kinematics_engine.py', 'SmallCN'), p('删除虚拟 forearm 计算；重写 wrist FE/RU 解剖轴与符号公式。', 'SmallCN')],
        [p('PY File/triangulation.py', 'SmallCN'), p('新增 3D 点反投影和双摄最大 reprojection error。', 'SmallCN')],
        [p('PY File/data_manager.py', 'SmallCN'), p('新增 Elbow 与 Forearm_Midpoint 列；旧 Forearm_Cutoff 保留为 midpoint 兼容别名。', 'SmallCN')],
        [p('PY File/ui_mainwindow.py', 'SmallCN'), p('3D 视图显示真实 elbow、前臂连线与 midpoint；移除虚拟 cutoff 文案。', 'SmallCN')],
        [p('tests/test_pose_elbow_wrist_angles.py', 'SmallCN'), p('10 项自动化测试覆盖符号、QC、三角测量、输出 schema 和采集分辨率。', 'SmallCN')],
        [p('README_FIRST / OS README', 'SmallCN'), p('增加 elbow 必须在双摄可见及 wrist N/A 行为说明。', 'SmallCN')],
    ]
    story.append(standard_table(file_rows, [53 * mm, 109 * mm]))
    story.append(PageBreak())

    story.extend([
        Spacer(1, 4 * mm),
        section_title('05', '验证结果'),
        standard_table([
            [p('验证项', 'SmallCN'), p('结果', 'SmallCN'), p('证据边界', 'SmallCN')],
            [p('Python compilation', 'SmallCN'), p('PASS', 'SmallCN'), p('main、camera、pose QC、kinematics、triangulation、data、UI、tests 均通过 py_compile。', 'SmallCN')],
            [p('Automated unit tests', 'SmallCN'), p('10/10 PASS', 'SmallCN'), p('在 typing_capture Python 3.11 环境执行。', 'SmallCN')],
            [p('左右 wrist deviation', 'SmallCN'), p('PASS', 'SmallCN'), p('左右 radial=+15°；左右 ulnar=-15°。', 'SmallCN')],
            [p('左右 flexion/extension', 'SmallCN'), p('PASS', 'SmallCN'), p('左右 flexion=+15°；左右 extension=-15°。', 'SmallCN')],
            [p('缺 elbow fail-closed', 'SmallCN'), p('PASS', 'SmallCN'), p('wrist keys 被省略，report 产生 N/A，不再生成 0°。', 'SmallCN')],
            [p('Pose QC', 'SmallCN'), p('PASS', 'SmallCN'), p('低 visibility、越界 elbow、错误 wrist association 均被拒绝。', 'SmallCN')],
            [p('Triangulation QC', 'SmallCN'), p('PASS', 'SmallCN'), p('合成双摄 3D elbow 与反投影误差测试通过。', 'SmallCN')],
            [p('Project imports', 'SmallCN'), p('PASS', 'SmallCN'), p('MediaPipe 0.10.14、PyQt5 与项目模块在 typing_capture 环境加载成功。', 'SmallCN')],
            [p('Hands + Pose runtime init', 'SmallCN'), p('PASS', 'SmallCN'), p('macOS Apple M5 环境成功初始化并关闭两个 detector。', 'SmallCN')],
            [p('真实双摄受试者 trial', 'SmallCN'), p('PENDING', 'SmallCN'), p('当前工作区无两台已标定相机可执行现场采集；不得把合成测试当作临床/现场验证。', 'SmallCN')],
        ], [47 * mm, 27 * mm, 88 * mm]),
        Spacer(1, 5 * mm),
        status_box(
            '证据边界',
            '代码路径、符号约定和 fail-closed 行为已经验证；真实受试者的 elbow detection rate、3D jitter、角度误差及实际 typing FPS 仍需在客户硬件上测量。',
            color=RED,
            background=colors.HexColor('#FCEEEE'),
        ),
        Spacer(1, 6 * mm),
        section_title('06', '客户现场复验步骤'),
        bullet('重新摆放两台相机，使左右 elbow、wrist 和 hand 在两个画面中同时可见；不要让 elbow 位于画面边缘。'),
        bullet('按 1920×1080 重新完成单摄和双摄标定。标定后不得移动相机。'),
        bullet('启动采集后确认画面出现 Left elbow / Right elbow 标记，并确认 3D 视图出现 wrist-elbow 紫色连线和橙色 midpoint。'),
        bullet('分别执行：右 radial、右 ulnar、左 radial、左 ulnar、双侧 flexion、双侧 extension。每个方向至少重复 3 次。'),
        bullet('检查缺 elbow 场景：遮挡一个 elbow，确认对应 wrist 行为变为 N/A，finger 结果仍可记录。'),
        bullet('记录真实 FPS、elbow 有效帧比例、reprojection rejection 比例，并与人工量角器或已知角度治具比较。'),
        Spacer(1, 5 * mm),
        p('首次运行 Pose 时，MediaPipe 可能下载轻量 Pose 模型；客户电脑需要在首次启动时联网。模型下载完成后可复用本地缓存。'),
    ])
    story.append(PageBreak())

    story.extend([
        section_title('07', '交付与兼容性说明'),
        p('GitHub 目标：<link href="https://github.com/MichaelSong222/Tung-Wah-Project.git" color="#2B6F9C">https://github.com/MichaelSong222/Tung-Wah-Project.git</link>'),
        p('公开仓库仅包含项目代码、测试、说明文件和本 PDF。客户反馈 WhatsApp 视频/截图、历史 report summary 与本地缓存已通过 .gitignore 排除，避免公开客户素材。'),
        p('Combined 3D CSV 新增以下列：'),
        standard_table([
            [p('新列', 'SmallCN'), p('内容', 'SmallCN')],
            [p('*_Elbow_X/Y/Z', 'SmallCN'), p('通过双摄 Pose elbow 三角测量得到的真实 elbow 3D。', 'SmallCN')],
            [p('*_Forearm_Midpoint_X/Y/Z', 'SmallCN'), p('(elbow + Hand wrist) / 2。', 'SmallCN')],
            [p('*_Forearm_Cutoff_X/Y/Z', 'SmallCN'), p('向后兼容别名；现在与 Forearm_Midpoint 相同，不再是手掌外推虚拟点。', 'SmallCN')],
        ], [64 * mm, 98 * mm]),
        Spacer(1, 6 * mm),
        p('建议验收标准', 'H2CN'),
        bullet('左右方向标签 100% 与受控动作一致。'),
        bullet('静态 neutral 时不再出现由虚拟手掌几何造成的固定 6-8° deviation。'),
        bullet('elbow 缺失时不出现伪 0°。'),
        bullet('客户相机分辨率与 calibration settings 完全一致。'),
        bullet('在目标电脑上记录并确认实时性能满足使用需求。'),
        Spacer(1, 12 * mm),
        status_box(
            '最终状态',
            '实现完成并通过静态、单元与运行时初始化验证。下一验证门槛是客户现场双摄、真实 elbow 可见条件下的 participant-level trial。',
        ),
        Spacer(1, 8 * mm),
        p('报告生成日期：2026-08-19<br/>生成工具：ReportLab；版面已通过 Poppler 渲染检查。', 'SmallCN'),
    ])
    return story


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    document = ReportDocTemplate(OUTPUT_PATH)
    document.build(build_story())
    print(OUTPUT_PATH)


if __name__ == '__main__':
    main()
