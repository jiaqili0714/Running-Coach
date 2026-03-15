"""
Reporter
生成 Excel 报告和 Markdown 分析
"""

import html
import pandas as pd
from datetime import datetime
from typing import Dict, List
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import LineChart, Reference


class HealthReporter:
    """生成健康数据分析报告"""
    
    def __init__(self, output_dir: str = '../output'):
        self.output_dir = output_dir

    @staticmethod
    def _score_color(score) -> str:
        if score is None or pd.isna(score):
            return '#6b7280'
        if score >= 80:
            return '#1d7f5f'
        if score >= 60:
            return '#d18b0f'
        return '#b5432a'

    @staticmethod
    def _status_label(status: str) -> str:
        mapping = {
            'ready': '状态良好',
            'caution': '谨慎推进',
            'rest': '优先恢复',
            'no_data': '数据不足',
        }
        return mapping.get(status, status)

    @staticmethod
    def _status_label_en(status: str) -> str:
        mapping = {
            'ready': 'Ready To Train',
            'caution': 'Proceed With Caution',
            'rest': 'Recovery First',
            'no_data': 'Insufficient Data',
        }
        return mapping.get(status, status)

    @staticmethod
    def _render_stat_card(title: str, value: str, subtitle: str = '', accent: str = '#0f766e') -> str:
        return f"""
        <section class="card stat-card">
          <p class="eyebrow">{html.escape(title)}</p>
          <h3 style="color:{accent}">{html.escape(value)}</h3>
          <p class="muted">{html.escape(subtitle)}</p>
        </section>
        """

    @staticmethod
    def _render_line_chart(df: pd.DataFrame, x_col: str, y_col: str, color: str, title: str, suffix: str = '') -> str:
        if df.empty or y_col not in df.columns or df[y_col].dropna().empty:
            return f"""
            <section class="card chart-card">
              <div class="chart-header"><h3>{html.escape(title)}</h3></div>
              <p class="muted">暂无可视化数据</p>
            </section>
            """

        chart_df = df[[x_col, y_col]].copy()
        chart_df = chart_df.dropna()
        chart_df[x_col] = chart_df[x_col].astype(str)
        values = chart_df[y_col].astype(float).tolist()
        labels = chart_df[x_col].tolist()

        if len(values) == 1:
            values = values * 2
            labels = labels * 2

        width = 520
        height = 180
        padding = 20
        min_value = min(values)
        max_value = max(values)
        value_range = max(max_value - min_value, 1)

        points = []
        for idx, value in enumerate(values):
            x = padding + idx * (width - 2 * padding) / (len(values) - 1)
            y = height - padding - ((value - min_value) / value_range) * (height - 2 * padding)
            points.append(f"{x:.1f},{y:.1f}")

        labels_html = ''.join(
            f'<span>{html.escape(label)}</span>' for label in labels[-6:]
        )
        latest = f"{values[-1]:.1f}{suffix}"

        return f"""
        <section class="card chart-card">
          <div class="chart-header">
            <h3>{html.escape(title)}</h3>
            <span class="chart-value">{html.escape(latest)}</span>
          </div>
          <svg viewBox="0 0 {width} {height}" class="chart-svg" role="img" aria-label="{html.escape(title)}">
            <polyline fill="none" stroke="{color}" stroke-width="4" points="{' '.join(points)}"></polyline>
          </svg>
          <div class="chart-labels">{labels_html}</div>
        </section>
        """

    @staticmethod
    def _render_list(items: List[str], item_class: str = 'bullet-list') -> str:
        if not items:
            return '<p class="muted">暂无内容</p>'
        rendered = ''.join(f'<li>{html.escape(item)}</li>' for item in items)
        return f'<ul class="{item_class}">{rendered}</ul>'

    @staticmethod
    def _translate_text_en(text: str) -> str:
        if not text:
            return ''

        replacements = [
            ('状态良好，可以进行高强度训练', 'Recovery looks good. You can handle higher-quality training this week.'),
            ('状态一般，建议中等强度训练', 'Recovery is moderate. Keep the week controlled and use only moderate intensity.'),
            ('需要恢复，建议休息或轻松跑', 'Recovery is limited. Prioritize rest or easy running.'),
            ('本周可安排 1 次阈值课和 1 次长跑专项课，质量课之间至少间隔 48 小时。', 'This week can support one threshold workout and one long-run specific session. Keep at least 48 hours between hard sessions.'),
            ('保留 1 次半马专项课即可，其余以轻松跑和恢复为主。', 'Keep only one half-marathon-specific quality session this week. Let the rest of the week stay easy and recovery-focused.'),
            ('暂停质量课 2-3 天，优先补眠、补碳水并控制总量。', 'Pause hard workouts for 2-3 days. Prioritize sleep, carbohydrates, and lower total load.'),
            ('最近睡眠得分偏低，先把睡眠拉回 7-8 小时再提高训练刺激。', 'Recent sleep score is low. Bring sleep back to 7-8 hours before adding more training stress.'),
            ('HRV 低于基线，下一次长跑建议缩短 20%-30%。', 'HRV is below baseline. Consider shortening the next long run by 20%-30%.'),
            ('下周总量建议控制在此基础上上下 10% 内。', 'Next week total volume should stay within about +/-10% of this recent load.'),
            ('半马预测目前主要由较短距离成绩外推，建议先把长跑提升到 16-18 km。', 'Your half marathon prediction still relies heavily on shorter-distance performances. Build your long run toward 16-18 km first.'),
            ('半马目标配速可先参考', 'Use this as an initial half marathon target pace reference:'),
            ('专项课以可控、稳定为主，不追求每次都跑到极限。', 'Specific workouts should feel controlled and steady rather than maximal every time.'),
            ('你的目标半马完赛时间是', 'Your target half marathon finish time is'),
            ('对应比赛均配约', 'which corresponds to an average race pace of about'),
            ('当前优先把周跑频率和长跑稳定下来，不急着频繁跑目标配速。', 'Right now, prioritize weekly consistency and stable long runs instead of forcing goal pace too often.'),
            ('每周加入 1 次 4-6 km 的半马配速稳态跑，建立对比赛节奏的熟悉度。', 'Add one 4-6 km steady segment at half marathon pace each week to build rhythm familiarity.'),
            ('长跑后段可加入 4-6 km 接近目标半马配速的渐进段，模拟比赛后半程。', 'In the second half of the long run, add a 4-6 km progression close to goal half marathon pace to simulate the later race stages.'),
            ('这一周先恢复，等睡眠和 HRV 回升后再继续推进半马专项。', 'Use this week to recover first, then resume half marathon-specific work once sleep and HRV rebound.'),
            ('主动恢复，先消化疲劳，再重新进入备赛节奏。', 'Use active recovery to absorb fatigue before re-entering structured race preparation.'),
            ('建立稳定跑量、轻松跑频率和长跑耐力，为半马专项打地基。', 'Build sustainable weekly volume, easy-run frequency, and long-run endurance as the foundation for half marathon training.'),
            ('开始加入阈值课和半马配速跑，提升持续输出能力。', 'Introduce threshold work and half marathon pace running to improve sustained output.'),
            ('围绕目标半马配速做专项训练，强化长时间稳态能力。', 'Center training around goal half marathon pace and strengthen your ability to hold a steady effort for longer.'),
            ('把周跑量逐步拉到可持续水平，长跑建立到 14-18 km。', 'Gradually bring weekly mileage to a sustainable level and build the long run to 14-18 km.'),
            ('提升乳酸阈值与稳定输出能力。', 'Improve lactate threshold and your ability to hold a steady pace.'),
            ('围绕目标配速适应半马比赛节奏。', 'Adapt to half marathon race rhythm around your target pace.'),
            ('保留状态，消除疲劳。', 'Preserve fitness while shedding fatigue.'),
            ('轻松跑为主，每周 1 次节奏跑入门，每周 1 次长跑，长跑配速保持在轻松跑范围。', 'Keep most mileage easy, add one introductory tempo run per week, and one long run at easy effort.'),
            ('每周 1 次阈值跑，1 次半马专项稳态跑，长跑后段可渐进到', 'One threshold run and one half-marathon-specific steady run per week. The final part of the long run can progress toward'),
            ('附近。', ''),
            ('每周 1 次半马配速跑，1 次长距离渐进跑，目标配速参考', 'One half marathon pace workout and one long progression run per week, using'),
            ('总量下降 30%-40%，保留少量短节奏和短加速跑，不再追求训练量。', 'Reduce total volume by 30%-40%, keep a small amount of short tempo and strides, and stop chasing volume.'),
            ('恢复优先周，暂停半马专项刺激', 'Recovery-first week. Pause half marathon-specific stress.'),
            ('半马基础期，先稳住跑量和有氧能力', 'Base phase for the half marathon. Stabilize mileage and aerobic strength first.'),
            ('半马提升期，开始加入专项配速和渐进长跑', 'Build phase for the half marathon. Start adding specific pace work and progression long runs.'),
            ('半马专项期，重点提升乳酸阈值和长距离耐力', 'Specific phase for the half marathon. Emphasize threshold work and long-run durability.'),
            ('恢复周', 'Recovery Week'),
            ('基础期', 'Base Phase'),
            ('提升期', 'Build Phase'),
            ('专项期', 'Specific Phase'),
            ('减量期', 'Taper'),
            ('建议持续', 'Recommended duration'),
            ('正常长距离', 'Standard long run'),
            ('缩短长距离', 'Reduced long run'),
            ('轻松慢跑或休息', 'Easy jog or full rest'),
            ('休息或交叉训练', 'Rest or cross-training'),
            ('休息', 'Rest'),
            ('恢复跑', 'Recovery run'),
            ('轻松跑', 'Easy run'),
            ('节奏跑', 'Tempo run'),
            ('间歇跑', 'Intervals'),
            ('阈值跑', 'Threshold run'),
            ('半马配速跑', 'Half marathon pace run'),
            ('专项稳态跑', 'Specific steady run'),
            ('组间慢跑', 'easy jog between reps'),
            ('后段', 'finish with'),
            ('渐进到', 'progressing toward'),
            ('结束后加 6 组加速跑', 'finish with 6 strides'),
            ('，', ', '),
            ('。', '.'),
            ('次', ' reps'),
            ('分钟', ' min'),
        ]

        translated = str(text)
        for source, target in replacements:
            translated = translated.replace(source, target)
        return translated
        
    def create_excel_dashboard(self, 
                               daily_summary: pd.DataFrame,
                               running_data: pd.DataFrame,
                               vdot_result: Dict,
                               recovery: Dict) -> str:
        """
        生成 Excel 仪表板
        
        Sheets:
        1. 每日汇总 - 睡眠/HRV/心率
        2. 跑步记录 - 所有跑步训练
        3. VDOT 分析 - 成绩预测
        4. 恢复状态 - 评分和建议
        """
        timestamp = datetime.now().strftime('%Y%m%d')
        filepath = f"{self.output_dir}/health_dashboard_{timestamp}.xlsx"
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Sheet 1: 每日汇总
            daily_summary.to_excel(writer, sheet_name='每日汇总', index=False)
            
            # Sheet 2: 跑步记录
            if not running_data.empty:
                cols = ['date', 'distance_km', 'duration_min', 'pace_min_per_km', 'HeartRate_avg']
                available_cols = [c for c in cols if c in running_data.columns]
                running_display = running_data[available_cols].copy()
                running_display.to_excel(writer, sheet_name='跑步记录', index=False)
            
            # Sheet 3: VDOT 预测
            if vdot_result.get('predictions'):
                pred_df = pd.DataFrame([{
                    'VDOT': vdot_result.get('vdot'),
                    '置信度': vdot_result.get('confidence'),
                    '半马专项可信度': vdot_result.get('half_marathon_confidence', {}).get('level'),
                    '基于数据': vdot_result.get('based_on'),
                    '5K预测': vdot_result['predictions'].get('5k', 'N/A'),
                    '10K预测': vdot_result['predictions'].get('10k', 'N/A'),
                    '半马预测': vdot_result['predictions'].get('half', 'N/A'),
                    '全马预测': vdot_result['predictions'].get('marathon', 'N/A'),
                }])
                pred_df.to_excel(writer, sheet_name='成绩预测', index=False)
            
            # Sheet 4: 恢复状态
            if recovery.get('score'):
                recovery_df = pd.DataFrame([{
                    '恢复评分': recovery.get('score'),
                    '状态': recovery.get('status'),
                    'HRV评分': recovery.get('breakdown', {}).get('hrv'),
                    '睡眠评分': recovery.get('breakdown', {}).get('sleep'),
                    '静息心率评分': recovery.get('breakdown', {}).get('resting_hr'),
                    '训练负荷评分': recovery.get('breakdown', {}).get('training_load'),
                    '近7天跑量(km)': recovery.get('training_load', {}).get('distance_km'),
                    '建议': recovery.get('recommendation'),
                }])
                recovery_df.to_excel(writer, sheet_name='恢复状态', index=False)
        
        return filepath
    
    def create_markdown_report(self,
                               vdot_result: Dict,
                               recovery: Dict,
                               training_plan: Dict) -> str:
        """
        生成 Markdown 分析报告
        """
        timestamp = datetime.now().strftime('%Y-%m-%d')
        filepath = f"{self.output_dir}/marathon_report_{timestamp}.md"
        
        report = f"""# 🏃 跑步表现分析报告

生成时间: {timestamp}

---

## 📊 VDOT 评估

**当前 VDOT**: {vdot_result.get('vdot', 'N/A')}  
**置信度**: {vdot_result.get('confidence', 'N/A')}  
**基于最近**: {vdot_result.get('based_on', 'N/A')} 次跑步  
**最近最长跑**: {vdot_result.get('longest_run_km', 'N/A')} km

半马专项可信度: {vdot_result.get('half_marathon_confidence', {}).get('level', 'N/A')}  
说明: {vdot_result.get('half_marathon_confidence', {}).get('reason', 'N/A')}

### 成绩预测

| 距离 | 预测成绩 |
|------|----------|
| 5K | {vdot_result.get('predictions', {}).get('5k', 'N/A')} |
| 10K | {vdot_result.get('predictions', {}).get('10k', 'N/A')} |
| 半程马拉松 | {vdot_result.get('predictions', {}).get('half', 'N/A')} |
| 全程马拉松 | {vdot_result.get('predictions', {}).get('marathon', 'N/A')} |

参考等效成绩表: {vdot_result.get('equivalent_performances', {})}

---

## 💚 恢复状态

**综合评分**: {recovery.get('score', 'N/A')}/100  
**状态**: {recovery.get('status', 'N/A')}

### 分项评分

| 指标 | 评分 |
|------|------|
| HRV | {recovery.get('breakdown', {}).get('hrv', 'N/A')}/100 |
| 睡眠 | {recovery.get('breakdown', {}).get('sleep', 'N/A')}/100 |
| 静息心率 | {recovery.get('breakdown', {}).get('resting_hr', 'N/A')}/100 |

### 今日建议

> {recovery.get('recommendation', '无建议')}

近 7 天训练负荷: {recovery.get('training_load', {}).get('distance_km', 'N/A')} km / {recovery.get('training_load', {}).get('runs', 'N/A')} 次

---

## 📅 下周训练计划

本周重点: {training_plan.get('focus', 'N/A')}
目标半马: {training_plan.get('goal_half_time', 'N/A')}  
目标均配: {training_plan.get('goal_half_pace', 'N/A')}  
当前阶段: {training_plan.get('cycle_phase', {}).get('phase', 'N/A')}  
阶段建议时长: {training_plan.get('cycle_phase', {}).get('recommended_duration', 'N/A')}  
阶段说明: {training_plan.get('cycle_phase', {}).get('summary', 'N/A')}

### 目标配速

| 类型 | 配速 |
|------|------|
| 轻松跑 | {training_plan.get('target_paces', {}).get('轻松跑', 'N/A')} |
| 节奏跑 | {training_plan.get('target_paces', {}).get('节奏跑', 'N/A')} |
| 间歇跑 | {training_plan.get('target_paces', {}).get('间歇跑', 'N/A')} |
| 半马配速 | {training_plan.get('target_paces', {}).get('半马配速', 'N/A')} |

### 日程安排

"""
        
        for day, workout in training_plan.get('weekly_structure', {}).items():
            report += f"- **{day}**: {workout}\n"

        report += "\n### 训练周期\n\n"
        for phase in training_plan.get('cycle_outline', []):
            prefix = '当前阶段' if phase.get('current') else '后续阶段'
            report += f"- {prefix} | **{phase.get('phase')}** | {phase.get('duration')} | {phase.get('goal')}\n"

        report += "\n### 训练建议\n\n"
        for item in training_plan.get('suggestions', []):
            report += f"- {item}\n"
        
        report += """

---

*报告由 Apple Health Pipeline 自动生成*
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report)
        
        return filepath

    def create_html_dashboard(
        self,
        daily_summary: pd.DataFrame,
        running_data: pd.DataFrame,
        vdot_result: Dict,
        recovery: Dict,
        training_plan: Dict,
    ) -> str:
        """生成可直接打开的静态 HTML dashboard。"""
        timestamp = datetime.now().strftime('%Y-%m-%d')
        filepath = f"{self.output_dir}/training_dashboard_{timestamp}.html"

        recent_runs = running_data.sort_values('start_date').tail(6).copy() if not running_data.empty else pd.DataFrame()
        if not recent_runs.empty:
            recent_runs['date_label'] = recent_runs['date'].astype(str)

        summary_tail = daily_summary.sort_values('date').tail(14).copy() if not daily_summary.empty else pd.DataFrame()
        if not summary_tail.empty:
            summary_tail['date_label'] = summary_tail['date'].astype(str)

        recovery_score = recovery.get('score')
        recovery_color = self._score_color(recovery_score)
        target_paces = training_plan.get('target_paces', {})
        cycle_phase = training_plan.get('cycle_phase', {})
        confidence = vdot_result.get('half_marathon_confidence', {})

        weekly_rows = ''.join(
            f"""
            <tr>
              <td>{html.escape(day)}</td>
              <td>{html.escape(workout)}</td>
            </tr>
            """
            for day, workout in training_plan.get('weekly_structure', {}).items()
        )

        cycle_rows = ''.join(
            f"""
            <div class="phase {'current' if item.get('current') else ''}">
              <div class="phase-top">
                <strong>{html.escape(item.get('phase', ''))}</strong>
                <span>{html.escape(item.get('duration', ''))}</span>
              </div>
              <p>{html.escape(item.get('goal', ''))}</p>
              <p class="muted">{html.escape(item.get('key_sessions', ''))}</p>
            </div>
            """
            for item in training_plan.get('cycle_outline', [])
        )

        prediction_cards = ''.join(
            self._render_stat_card(
                title=label,
                value=vdot_result.get('predictions', {}).get(key, 'N/A'),
                subtitle='基于最近跑步表现投影',
                accent='#0b5fff' if key == 'half' else '#155e75',
            )
            for key, label in [('5k', '5K'), ('10k', '10K'), ('half', '半马'), ('marathon', '全马')]
        )

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Half Marathon Dashboard</title>
  <style>
    :root {{
      --bg: #f4efe5;
      --panel: rgba(255,255,255,0.88);
      --ink: #1c1917;
      --muted: #57534e;
      --line: rgba(28,25,23,0.08);
      --hero: linear-gradient(135deg, #f08b3e 0%, #f3c969 45%, #f7efe4 100%);
      --accent: #0f766e;
      --accent-2: #0b5fff;
      --shadow: 0 18px 50px rgba(120, 84, 32, 0.16);
      --radius: 24px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      background:
        radial-gradient(circle at top left, rgba(240,139,62,0.22), transparent 26%),
        radial-gradient(circle at bottom right, rgba(11,95,255,0.14), transparent 22%),
        var(--bg);
      color: var(--ink);
    }}
    .shell {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 28px 20px 56px;
    }}
    .hero {{
      background: var(--hero);
      border-radius: 32px;
      padding: 28px;
      box-shadow: var(--shadow);
      display: grid;
      gap: 18px;
    }}
    .hero h1 {{
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.8rem);
      line-height: 0.95;
      letter-spacing: -0.04em;
      max-width: 10ch;
    }}
    .hero-grid, .grid {{
      display: grid;
      gap: 16px;
      grid-template-columns: repeat(12, 1fr);
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(10px);
    }}
    .hero-note {{ max-width: 60ch; color: var(--muted); font-size: 1rem; }}
    .span-3 {{ grid-column: span 3; }}
    .span-4 {{ grid-column: span 4; }}
    .span-5 {{ grid-column: span 5; }}
    .span-6 {{ grid-column: span 6; }}
    .span-7 {{ grid-column: span 7; }}
    .span-8 {{ grid-column: span 8; }}
    .span-12 {{ grid-column: 1 / -1; }}
    .eyebrow {{
      margin: 0 0 8px;
      font-size: 0.78rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
    }}
    h2, h3 {{ margin: 0 0 8px; }}
    .stat-card h3 {{ margin: 0; font-size: 2rem; letter-spacing: -0.04em; }}
    .muted {{ color: var(--muted); }}
    .section-title {{ margin: 28px 0 12px; font-size: 1.25rem; }}
    .chart-card {{ min-height: 280px; }}
    .chart-header {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 10px;
    }}
    .chart-svg {{
      width: 100%;
      height: auto;
      border-radius: 18px;
      background: linear-gradient(180deg, rgba(255,255,255,0.8), rgba(247,239,228,0.6));
    }}
    .chart-labels {{
      display: flex;
      justify-content: space-between;
      gap: 8px;
      margin-top: 8px;
      color: var(--muted);
      font-size: 0.75rem;
    }}
    .bullet-list {{
      padding-left: 18px;
      margin: 0;
      display: grid;
      gap: 10px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.95rem;
    }}
    td, th {{
      text-align: left;
      padding: 12px 0;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
    }}
    .phase-stack {{
      display: grid;
      gap: 12px;
    }}
    .phase {{
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px 16px;
      background: rgba(255,255,255,0.72);
    }}
    .phase.current {{
      border-color: rgba(11,95,255,0.35);
      background: linear-gradient(180deg, rgba(11,95,255,0.08), rgba(255,255,255,0.82));
    }}
    .phase-top {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 6px;
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 999px;
      background: rgba(255,255,255,0.78);
      border: 1px solid var(--line);
      font-size: 0.92rem;
    }}
    .pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }}
    @media (max-width: 900px) {{
      .span-3, .span-4, .span-5, .span-6, .span-7, .span-8 {{ grid-column: 1 / -1; }}
      .hero {{ padding: 22px; }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <p class="eyebrow">Apple Health Half Marathon Dashboard</p>
      <h1>2:15 半马目标，拆成可以执行的训练节奏。</h1>
      <p class="hero-note">这个 dashboard 聚合了近期跑步表现、恢复状态、半马预测可信度和当前训练周期，帮助你判断现在更适合推进专项，还是先把恢复和基础打稳。</p>
      <div class="pills">
        <span class="pill">目标半马 {html.escape(training_plan.get('goal_half_time', 'N/A'))}</span>
        <span class="pill">目标均配 {html.escape(training_plan.get('goal_half_pace', 'N/A'))}</span>
        <span class="pill">当前阶段 {html.escape(cycle_phase.get('phase', 'N/A'))}</span>
        <span class="pill">半马可信度 {html.escape(confidence.get('level', 'N/A'))}</span>
      </div>
    </section>

    <div class="hero-grid" style="margin-top:18px;">
      <div class="span-3">{self._render_stat_card('恢复评分', f"{recovery_score or 'N/A'}/100", self._status_label(recovery.get('status', 'no_data')), recovery_color)}</div>
      <div class="span-3">{self._render_stat_card('当前 VDOT', str(vdot_result.get('vdot', 'N/A')), f"最近 {vdot_result.get('based_on', 'N/A')} 次跑步", '#155e75')}</div>
      <div class="span-3">{self._render_stat_card('近 7 天跑量', f"{recovery.get('training_load', {}).get('distance_km', 'N/A')} km", f"{recovery.get('training_load', {}).get('runs', 'N/A')} 次训练", '#7c3aed')}</div>
      <div class="span-3">{self._render_stat_card('最长跑', f"{vdot_result.get('longest_run_km', 'N/A')} km", confidence.get('reason', '半马预测可信度待提升'), '#b45309')}</div>
    </div>

    <h2 class="section-title">比赛预测</h2>
    <div class="grid">{prediction_cards}</div>

    <h2 class="section-title">恢复与趋势</h2>
    <div class="grid">
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'sleep_duration', '#0f766e', '睡眠时长趋势', 'h')}</div>
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'hrv_mean', '#0b5fff', 'HRV 趋势', 'ms')}</div>
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'resting_hr', '#b45309', '静息心率趋势', 'bpm')}</div>
      <div class="span-6">{self._render_line_chart(recent_runs, 'date_label', 'distance_km', '#7c3aed', '近期跑量趋势', 'km')}</div>
    </div>

    <h2 class="section-title">本周训练建议</h2>
    <div class="grid">
      <section class="card span-7">
        <p class="eyebrow">Weekly Plan</p>
        <h3>{html.escape(training_plan.get('focus', 'N/A'))}</h3>
        <p class="muted">{html.escape(cycle_phase.get('summary', ''))}</p>
        <table>
          <tbody>
            {weekly_rows}
          </tbody>
        </table>
      </section>
      <section class="card span-5">
        <p class="eyebrow">Target Paces</p>
        <h3>配速参考</h3>
        <div class="phase-stack">
          <div class="phase"><strong>轻松跑</strong><p>{html.escape(target_paces.get('轻松跑', 'N/A'))}</p></div>
          <div class="phase"><strong>节奏跑</strong><p>{html.escape(target_paces.get('节奏跑', 'N/A'))}</p></div>
          <div class="phase"><strong>间歇跑</strong><p>{html.escape(target_paces.get('间歇跑', 'N/A'))}</p></div>
          <div class="phase current"><strong>半马配速</strong><p>{html.escape(target_paces.get('半马配速', 'N/A'))}</p></div>
        </div>
      </section>
    </div>

    <h2 class="section-title">训练周期</h2>
    <div class="grid">
      <section class="card span-5">
        <p class="eyebrow">Current Phase</p>
        <h3>{html.escape(cycle_phase.get('phase', 'N/A'))}</h3>
        <p>{html.escape(cycle_phase.get('summary', ''))}</p>
        <p class="muted">建议持续 {html.escape(cycle_phase.get('recommended_duration', 'N/A'))}</p>
      </section>
      <section class="card span-7">
        <p class="eyebrow">Cycle Outline</p>
        <div class="phase-stack">
          {cycle_rows}
        </div>
      </section>
    </div>

    <h2 class="section-title">关键建议</h2>
    <div class="grid">
      <section class="card span-6">
        <p class="eyebrow">Coach Notes</p>
        <h3>下一步优先级</h3>
        {self._render_list(training_plan.get('suggestions', []))}
      </section>
      <section class="card span-6">
        <p class="eyebrow">Prediction Notes</p>
        <h3>预测解读</h3>
        {self._render_list([
          f"半马预测可信度: {confidence.get('level', 'N/A')}",
          confidence.get('reason', '暂无说明'),
          f"最近平均单次跑距离 {vdot_result.get('avg_run_distance_km', 'N/A')} km，最长跑 {vdot_result.get('longest_run_km', 'N/A')} km。",
          f"当前目标配速约 {training_plan.get('goal_half_pace', 'N/A')}，可与实际专项配速 {target_paces.get('半马配速', 'N/A')} 对照使用。",
        ])}
      </section>
    </div>
  </main>
</body>
</html>
"""

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return filepath

    def create_html_dashboard_en(
        self,
        daily_summary: pd.DataFrame,
        running_data: pd.DataFrame,
        vdot_result: Dict,
        recovery: Dict,
        training_plan: Dict,
    ) -> str:
        """Generate an English static HTML dashboard."""
        timestamp = datetime.now().strftime('%Y-%m-%d')
        filepath = f"{self.output_dir}/training_dashboard_en_{timestamp}.html"

        recent_runs = running_data.sort_values('start_date').tail(6).copy() if not running_data.empty else pd.DataFrame()
        if not recent_runs.empty:
            recent_runs['date_label'] = recent_runs['date'].astype(str)

        summary_tail = daily_summary.sort_values('date').tail(14).copy() if not daily_summary.empty else pd.DataFrame()
        if not summary_tail.empty:
            summary_tail['date_label'] = summary_tail['date'].astype(str)

        recovery_score = recovery.get('score')
        recovery_color = self._score_color(recovery_score)
        target_paces = training_plan.get('target_paces', {})
        cycle_phase = training_plan.get('cycle_phase', {})
        confidence = vdot_result.get('half_marathon_confidence', {})

        day_map = {
            '周一': 'Monday',
            '周二': 'Tuesday',
            '周三': 'Wednesday',
            '周四': 'Thursday',
            '周五': 'Friday',
            '周六': 'Saturday',
            '周日': 'Sunday',
        }
        phase_map = {
            '恢复周': 'Recovery Week',
            '基础期': 'Base Phase',
            '提升期': 'Build Phase',
            '专项期': 'Specific Phase',
            '减量期': 'Taper',
        }

        weekly_rows = ''.join(
            f"""
            <tr>
              <td>{html.escape(day_map.get(day, day))}</td>
              <td>{html.escape(self._translate_text_en(workout))}</td>
            </tr>
            """
            for day, workout in training_plan.get('weekly_structure', {}).items()
        )

        cycle_rows = ''.join(
            f"""
            <div class="phase {'current' if item.get('current') else ''}">
              <div class="phase-top">
                <strong>{html.escape(phase_map.get(item.get('phase', ''), item.get('phase', '')))}</strong>
                <span>{html.escape(item.get('duration', ''))}</span>
              </div>
              <p>{html.escape(self._translate_text_en(item.get('goal', '')))}</p>
              <p class="muted">{html.escape(self._translate_text_en(item.get('key_sessions', '')))}</p>
            </div>
            """
            for item in training_plan.get('cycle_outline', [])
        )

        prediction_cards = ''.join(
            self._render_stat_card(
                title=label,
                value=vdot_result.get('predictions', {}).get(key, 'N/A'),
                subtitle='Projection from recent running performances',
                accent='#0b5fff' if key == 'half' else '#155e75',
            )
            for key, label in [('5k', '5K'), ('10k', '10K'), ('half', 'Half Marathon'), ('marathon', 'Marathon')]
        )

        english_suggestions = [
            f"Half marathon prediction confidence: {confidence.get('level', 'N/A')}.",
            self._translate_text_en(confidence.get('reason', 'No explanation available.')),
            f"Goal half marathon pace: {training_plan.get('goal_half_pace', 'N/A')}.",
        ]
        english_suggestions.extend(
            self._translate_text_en(item) for item in training_plan.get('suggestions', [])
        )

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Half Marathon Dashboard</title>
  <style>
    :root {{
      --bg: #f3f0e8;
      --panel: rgba(255,255,255,0.9);
      --ink: #161412;
      --muted: #5f5a54;
      --line: rgba(22,20,18,0.08);
      --hero: linear-gradient(135deg, #ff9c52 0%, #f7d27f 45%, #f7f2ea 100%);
      --shadow: 0 18px 50px rgba(120, 84, 32, 0.16);
      --radius: 24px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      background:
        radial-gradient(circle at top left, rgba(240,139,62,0.22), transparent 26%),
        radial-gradient(circle at bottom right, rgba(11,95,255,0.14), transparent 22%),
        var(--bg);
      color: var(--ink);
    }}
    .shell {{ max-width: 1200px; margin: 0 auto; padding: 28px 20px 56px; }}
    .hero {{
      background: var(--hero);
      border-radius: 32px;
      padding: 28px;
      box-shadow: var(--shadow);
      display: grid;
      gap: 18px;
    }}
    .hero h1 {{
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.8rem);
      line-height: 0.95;
      letter-spacing: -0.04em;
      max-width: 11ch;
    }}
    .hero-grid, .grid {{ display: grid; gap: 16px; grid-template-columns: repeat(12, 1fr); }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(10px);
    }}
    .hero-note {{ max-width: 62ch; color: var(--muted); font-size: 1rem; }}
    .span-3 {{ grid-column: span 3; }}
    .span-5 {{ grid-column: span 5; }}
    .span-6 {{ grid-column: span 6; }}
    .span-7 {{ grid-column: span 7; }}
    .eyebrow {{
      margin: 0 0 8px;
      font-size: 0.78rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
    }}
    h2, h3 {{ margin: 0 0 8px; }}
    .stat-card h3 {{ margin: 0; font-size: 2rem; letter-spacing: -0.04em; }}
    .muted {{ color: var(--muted); }}
    .section-title {{ margin: 28px 0 12px; font-size: 1.25rem; }}
    .chart-card {{ min-height: 280px; }}
    .chart-header {{
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 10px;
    }}
    .chart-svg {{
      width: 100%;
      height: auto;
      border-radius: 18px;
      background: linear-gradient(180deg, rgba(255,255,255,0.8), rgba(247,239,228,0.6));
    }}
    .chart-labels {{
      display: flex;
      justify-content: space-between;
      gap: 8px;
      margin-top: 8px;
      color: var(--muted);
      font-size: 0.75rem;
    }}
    .bullet-list {{ padding-left: 18px; margin: 0; display: grid; gap: 10px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; }}
    td, th {{
      text-align: left;
      padding: 12px 0;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
    }}
    .phase-stack {{ display: grid; gap: 12px; }}
    .phase {{
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px 16px;
      background: rgba(255,255,255,0.72);
    }}
    .phase.current {{
      border-color: rgba(11,95,255,0.35);
      background: linear-gradient(180deg, rgba(11,95,255,0.08), rgba(255,255,255,0.82));
    }}
    .phase-top {{ display: flex; justify-content: space-between; gap: 12px; margin-bottom: 6px; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 999px;
      background: rgba(255,255,255,0.78);
      border: 1px solid var(--line);
      font-size: 0.92rem;
    }}
    .pills {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    @media (max-width: 900px) {{
      .span-3, .span-5, .span-6, .span-7 {{ grid-column: 1 / -1; }}
      .hero {{ padding: 22px; }}
    }}
  </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <p class="eyebrow">Apple Health Half Marathon Dashboard</p>
      <h1>Turn a 2:15 half marathon goal into a weekly training rhythm.</h1>
      <p class="hero-note">This dashboard combines recent running performance, recovery signals, half marathon prediction confidence, and your current training phase so you can decide whether to push, maintain, or recover.</p>
      <div class="pills">
        <span class="pill">Goal Half {html.escape(training_plan.get('goal_half_time', 'N/A'))}</span>
        <span class="pill">Goal Pace {html.escape(training_plan.get('goal_half_pace', 'N/A'))}</span>
        <span class="pill">Current Phase {html.escape(phase_map.get(cycle_phase.get('phase', ''), cycle_phase.get('phase', 'N/A')))}</span>
        <span class="pill">Confidence {html.escape(confidence.get('level', 'N/A'))}</span>
      </div>
    </section>

    <div class="hero-grid" style="margin-top:18px;">
      <div class="span-3">{self._render_stat_card('Recovery Score', f"{recovery_score or 'N/A'}/100", self._status_label_en(recovery.get('status', 'no_data')), recovery_color)}</div>
      <div class="span-3">{self._render_stat_card('Current VDOT', str(vdot_result.get('vdot', 'N/A')), f"Based on {vdot_result.get('based_on', 'N/A')} recent runs", '#155e75')}</div>
      <div class="span-3">{self._render_stat_card('Last 7 Days', f"{recovery.get('training_load', {}).get('distance_km', 'N/A')} km", f"{recovery.get('training_load', {}).get('runs', 'N/A')} runs", '#7c3aed')}</div>
      <div class="span-3">{self._render_stat_card('Longest Run', f"{vdot_result.get('longest_run_km', 'N/A')} km", self._translate_text_en(confidence.get('reason', 'Prediction confidence needs more long-run support')), '#b45309')}</div>
    </div>

    <h2 class="section-title">Race Projections</h2>
    <div class="grid">{prediction_cards}</div>

    <h2 class="section-title">Recovery Trends</h2>
    <div class="grid">
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'sleep_duration', '#0f766e', 'Sleep Duration', 'h')}</div>
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'hrv_mean', '#0b5fff', 'HRV', 'ms')}</div>
      <div class="span-6">{self._render_line_chart(summary_tail, 'date_label', 'resting_hr', '#b45309', 'Resting Heart Rate', 'bpm')}</div>
      <div class="span-6">{self._render_line_chart(recent_runs, 'date_label', 'distance_km', '#7c3aed', 'Recent Run Distance', 'km')}</div>
    </div>

    <h2 class="section-title">Weekly Plan</h2>
    <div class="grid">
      <section class="card span-7">
        <p class="eyebrow">Weekly Structure</p>
        <h3>{html.escape(self._translate_text_en(training_plan.get('focus', 'N/A')))}</h3>
        <p class="muted">{html.escape(self._translate_text_en(cycle_phase.get('summary', '')))}</p>
        <table>
          <tbody>
            {weekly_rows}
          </tbody>
        </table>
      </section>
      <section class="card span-5">
        <p class="eyebrow">Target Paces</p>
        <h3>Pacing Guide</h3>
        <div class="phase-stack">
          <div class="phase"><strong>Easy</strong><p>{html.escape(target_paces.get('轻松跑', 'N/A'))}</p></div>
          <div class="phase"><strong>Tempo</strong><p>{html.escape(target_paces.get('节奏跑', 'N/A'))}</p></div>
          <div class="phase"><strong>Interval</strong><p>{html.escape(target_paces.get('间歇跑', 'N/A'))}</p></div>
          <div class="phase current"><strong>Half Marathon Pace</strong><p>{html.escape(target_paces.get('半马配速', 'N/A'))}</p></div>
        </div>
      </section>
    </div>

    <h2 class="section-title">Training Cycle</h2>
    <div class="grid">
      <section class="card span-5">
        <p class="eyebrow">Current Phase</p>
        <h3>{html.escape(phase_map.get(cycle_phase.get('phase', ''), cycle_phase.get('phase', 'N/A')))}</h3>
        <p>{html.escape(self._translate_text_en(cycle_phase.get('summary', '')))}</p>
        <p class="muted">Recommended duration: {html.escape(cycle_phase.get('recommended_duration', 'N/A'))}</p>
      </section>
      <section class="card span-7">
        <p class="eyebrow">Cycle Outline</p>
        <div class="phase-stack">
          {cycle_rows}
        </div>
      </section>
    </div>

    <h2 class="section-title">Coach Notes</h2>
    <div class="grid">
      <section class="card span-6">
        <p class="eyebrow">Recommendations</p>
        <h3>What To Prioritize Next</h3>
        {self._render_list(english_suggestions)}
      </section>
      <section class="card span-6">
        <p class="eyebrow">Prediction Notes</p>
        <h3>How To Read This Forecast</h3>
        {self._render_list([
          f"Half marathon confidence: {confidence.get('level', 'N/A')}",
          f"Average run distance: {vdot_result.get('avg_run_distance_km', 'N/A')} km",
          f"Longest run: {vdot_result.get('longest_run_km', 'N/A')} km",
          f"Goal race pace: {training_plan.get('goal_half_pace', 'N/A')}",
        ])}
      </section>
    </div>
  </main>
</body>
</html>
"""

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return filepath


if __name__ == '__main__':
    # 测试
    reporter = HealthReporter()
    print("Reporter ready")
