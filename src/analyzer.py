"""
Performance Analyzer
VDOT 计算 + 恢复评分 + 训练计划
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional


class VDOTCalculator:
    """基于 Jack Daniels VDOT 模型"""

    RACE_DISTANCES_KM = {
        '5k': 5.0,
        '10k': 10.0,
        'half': 21.0975,
        'marathon': 42.195,
    }
    HALF_MARATHON_SPECIFIC_DISTANCE_KM = 16.0
    
    # VDOT 对应成绩表 (部分)
    VDOT_TABLE = {
        30: {'5k': '26:17', '10k': '54:45', 'half': '2:01:00', 'marathon': '4:11:00'},
        35: {'5k': '22:20', '10k': '46:25', 'half': '1:42:45', 'marathon': '3:33:00'},
        40: {'5k': '19:35', '10k': '40:42', 'half': '1:30:00', 'marathon': '2:57:00'},
        45: {'5k': '17:24', '10k': '36:12', 'half': '1:20:00', 'marathon': '2:37:00'},
        50: {'5k': '15:42', '10k': '32:39', 'half': '1:12:00', 'marathon': '2:21:00'},
        55: {'5k': '14:18', '10k': '29:43', 'half': '1:05:30', 'marathon': '2:08:00'},
        60: {'5k': '13:07', '10k': '27:14', 'half': '1:00:00', 'marathon': '1:57:00'},
        65: {'5k': '12:05', '10k': '25:07', 'half': '55:20', 'marathon': '1:48:00'},
    }
    
    @staticmethod
    def time_to_seconds(time_str: str) -> int:
        """将时间字符串转为秒"""
        parts = time_str.split(':')
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        elif len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        return 0
    
    @staticmethod
    def seconds_to_time(seconds: int) -> str:
        """将秒转为时间字符串"""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        return f"{minutes}:{secs:02d}"

    @staticmethod
    def time_str_to_minutes(time_str: str) -> float:
        """将时间字符串转为分钟。"""
        total_seconds = VDOTCalculator.time_to_seconds(time_str)
        return total_seconds / 60
    
    def calculate_vdot(self, distance_km: float, time_minutes: float) -> float:
        """
        根据跑步成绩计算 VDOT (使用 Daniels 公式)
        
        Args:
            distance_km: 距离（公里）
            time_minutes: 时间（分钟）
        """
        # 配速 (min/km)
        pace = time_minutes / distance_km
        
        # Daniels VDOT 近似公式 (基于 5K-全马距离)
        # VDOT ≈ 参考配速对应的值
        # 5:00/km ≈ VDOT 50, 6:00/km ≈ VDOT 40, 7:00/km ≈ VDOT 32
        
        if distance_km >= 5:
            # 基于配速的估算 (每快 1 min/km ≈ +10 VDOT)
            vdot = 50 - (pace - 5.0) * 10
        else:
            # 短距离配速更快，适当调整
            vdot = 50 - (pace - 4.5) * 8
        
        # 限制在合理范围
        vdot = max(20, min(85, vdot))
        
        return round(vdot, 1)

    def project_time(self, base_distance_km: float, base_time_minutes: float, target_distance_km: float) -> float:
        """使用 Riegel 公式从近期成绩投影到目标距离。"""
        if base_distance_km <= 0 or base_time_minutes <= 0 or target_distance_km <= 0:
            return 0.0

        exponent = 1.06
        return base_time_minutes * (target_distance_km / base_distance_km) ** exponent
    
    def predict_race_times(self, vdot: float) -> Dict[str, str]:
        """根据 VDOT 预测各距离成绩"""
        # 找最接近的 VDOT
        vdots = sorted(self.VDOT_TABLE.keys())
        closest_vdot = min(vdots, key=lambda x: abs(x - vdot))

        return self.VDOT_TABLE.get(closest_vdot, {})

    def _build_run_candidate(self, run: pd.Series) -> Optional[Dict]:
        """把单次跑步转换成可用于比赛预测的候选表现。"""
        dist = run.get('distance_km')
        dur = run.get('duration_min')
        if pd.isna(dist) or pd.isna(dur) or dist < 3 or dur <= 0:
            return None

        vdot = self.calculate_vdot(dist, dur)
        projections = {
            race: self.project_time(dist, dur, target_dist)
            for race, target_dist in self.RACE_DISTANCES_KM.items()
        }

        return {
            'date': run.get('date'),
            'distance': dist,
            'duration_min': dur,
            'pace': run.get('pace_min_per_km', np.nan),
            'vdot': vdot,
            'projections': projections,
        }

    def _format_projection(self, projected_minutes: float) -> str:
        """把分钟格式化为比赛时间字符串。"""
        total_seconds = int(round(projected_minutes * 60))
        return self.seconds_to_time(total_seconds)

    @staticmethod
    def _window_start(df: pd.DataFrame, days: int, date_col: str = 'start_date') -> pd.Timestamp:
        """按数据中的最新日期计算最近 N 天窗口。"""
        if df.empty or date_col not in df.columns:
            return pd.NaT

        latest = pd.to_datetime(df[date_col], errors='coerce').max()
        if pd.isna(latest):
            return pd.NaT

        return latest.normalize() - pd.Timedelta(days=max(days - 1, 0))
    
    def estimate_from_recent_runs(self, runs_df: pd.DataFrame) -> Dict:
        """
        从最近跑步数据估算 VDOT
        """
        if runs_df.empty:
            return {'vdot': None, 'confidence': 'low'}
        
        # 取最近 4 周数据
        cutoff = self._window_start(runs_df, 28, 'start_date')
        if pd.isna(cutoff):
            recent = runs_df.iloc[0:0].copy()
        else:
            recent = runs_df[runs_df['start_date'] >= cutoff].copy()
        
        if recent.empty:
            recent = runs_df.tail(10)  # 取最近10次
        
        candidates = []
        
        for _, run in recent.iterrows():
            candidate = self._build_run_candidate(run)
            if candidate:
                candidates.append(candidate)

        if not candidates:
            return {'vdot': None, 'confidence': 'low'}
        
        vdot_df = pd.DataFrame(candidates)
        
        # 加权平均（长距离权重更高）
        vdot_df['weight'] = np.sqrt(vdot_df['distance'])
        weighted_vdot = (vdot_df['vdot'] * vdot_df['weight']).sum() / vdot_df['weight'].sum()

        projected_races = {}
        for race in self.RACE_DISTANCES_KM:
            race_minutes = vdot_df['projections'].apply(lambda item: item[race])
            weighted_minutes = (race_minutes * vdot_df['weight']).sum() / vdot_df['weight'].sum()
            projected_races[race] = self._format_projection(weighted_minutes)

        longest_run = float(vdot_df['distance'].max())
        avg_distance = float(vdot_df['distance'].mean())
        quality_run_count = int((vdot_df['distance'] >= 8).sum())
        if len(vdot_df) >= 5 and longest_run >= 16:
            confidence = 'high'
        elif len(vdot_df) >= 3 and longest_run >= 10:
            confidence = 'medium'
        else:
            confidence = 'low'

        half_confidence = 'low'
        half_reason = '近期跑步数据较少，半马预测更多依赖短距离外推。'
        if len(vdot_df) >= 6 and longest_run >= 18 and quality_run_count >= 3:
            half_confidence = 'high'
            half_reason = '近期已有较稳定的中长距离训练，半马预测可信度较高。'
        elif len(vdot_df) >= 4 and longest_run >= self.HALF_MARATHON_SPECIFIC_DISTANCE_KM:
            half_confidence = 'medium'
            half_reason = '已有一定半马专项支撑，但长距离和专项课还可以继续补强。'

        return {
            'vdot': round(weighted_vdot, 1),
            'confidence': confidence,
            'based_on': len(vdot_df),
            'recent_runs': vdot_df[['date', 'distance', 'duration_min', 'pace', 'vdot']].tail(5).to_dict('records'),
            'predictions': projected_races,
            'equivalent_performances': self.predict_race_times(weighted_vdot),
            'longest_run_km': round(longest_run, 1),
            'avg_run_distance_km': round(avg_distance, 1),
            'quality_run_count': quality_run_count,
            'half_marathon_confidence': {
                'level': half_confidence,
                'reason': half_reason,
                'specific_long_run_ready': longest_run >= self.HALF_MARATHON_SPECIFIC_DISTANCE_KM,
            },
        }


class RecoveryAnalyzer:
    """恢复状态分析"""
    
    def __init__(self, daily_summary: pd.DataFrame):
        self.summary = daily_summary

    @staticmethod
    def summarize_training_load(runs_df: pd.DataFrame, days: int = 7) -> Dict:
        """提取近期训练负荷，用于恢复与训练建议。"""
        if runs_df.empty:
            return {
                'period_days': days,
                'runs': 0,
                'distance_km': 0.0,
                'duration_min': 0.0,
                'avg_pace_min_per_km': None,
            }

        latest = pd.to_datetime(runs_df['start_date'], errors='coerce').max()
        cutoff = latest.normalize() - pd.Timedelta(days=max(days - 1, 0))
        recent_runs = runs_df[pd.to_datetime(runs_df['start_date'], errors='coerce') >= cutoff].copy()

        if recent_runs.empty:
            return {
                'period_days': days,
                'runs': 0,
                'distance_km': 0.0,
                'duration_min': 0.0,
                'avg_pace_min_per_km': None,
            }

        distance = float(recent_runs.get('distance_km', pd.Series(dtype=float)).fillna(0).sum())
        duration = float(recent_runs.get('duration_min', pd.Series(dtype=float)).fillna(0).sum())
        avg_pace = duration / distance if distance > 0 else None

        return {
            'period_days': days,
            'runs': int(len(recent_runs)),
            'distance_km': round(distance, 1),
            'duration_min': round(duration, 1),
            'avg_pace_min_per_km': round(avg_pace, 2) if avg_pace else None,
        }
        
    def calculate_recovery_score(self, training_load: Optional[Dict] = None) -> Dict:
        """
        计算综合恢复评分 (0-100)
        
        基于:
        - HRV 趋势 (vs 个人基线)
        - 睡眠质量
        - 静息心率趋势
        """
        if self.summary.empty:
            return {'score': None, 'status': 'no_data'}
        
        latest = self.summary.iloc[-1]
        
        scores = {}
        
        # HRV 评分 (40%)
        if pd.notna(latest.get('hrv_mean')) and pd.notna(latest.get('hrv_mean_7d_avg')):
            hrv_ratio = latest['hrv_mean'] / latest['hrv_mean_7d_avg']
            if hrv_ratio >= 1.05:
                scores['hrv'] = 100  # 高于基线，恢复好
            elif hrv_ratio >= 0.95:
                scores['hrv'] = 80
            elif hrv_ratio >= 0.90:
                scores['hrv'] = 60
            else:
                scores['hrv'] = 40  # 明显低于基线
        else:
            scores['hrv'] = 50
        
        # 睡眠评分 (35%)
        if pd.notna(latest.get('sleep_duration')):
            sleep_hours = latest['sleep_duration']
            if sleep_hours >= 8:
                scores['sleep'] = 100
            elif sleep_hours >= 7:
                scores['sleep'] = 85
            elif sleep_hours >= 6:
                scores['sleep'] = 70
            elif sleep_hours >= 5:
                scores['sleep'] = 50
            else:
                scores['sleep'] = 30
        else:
            scores['sleep'] = 50
        
        # 静息心率评分 (25%) - 越低越好
        if pd.notna(latest.get('resting_hr')) and pd.notna(latest.get('resting_hr_7d_avg')):
            hr_ratio = latest['resting_hr'] / latest['resting_hr_7d_avg']
            if hr_ratio <= 0.98:
                scores['resting_hr'] = 100
            elif hr_ratio <= 1.02:
                scores['resting_hr'] = 80
            elif hr_ratio <= 1.05:
                scores['resting_hr'] = 60
            else:
                scores['resting_hr'] = 40
        else:
            scores['resting_hr'] = 50

        load_score = 50
        if training_load and training_load.get('runs', 0) > 0:
            distance_7d = training_load.get('distance_km', 0)
            if distance_7d <= 25:
                load_score = 90
            elif distance_7d <= 45:
                load_score = 75
            elif distance_7d <= 65:
                load_score = 60
            else:
                load_score = 40
        scores['training_load'] = load_score
        
        # 加权总分
        total_score = (
            scores['hrv'] * 0.35 +
            scores['sleep'] * 0.30 +
            scores['resting_hr'] * 0.20 +
            scores['training_load'] * 0.15
        )
        
        # 状态判断
        if total_score >= 80:
            status = 'ready'
            recommendation = '状态良好，可以进行高强度训练'
        elif total_score >= 60:
            status = 'caution'
            recommendation = '状态一般，建议中等强度训练'
        else:
            status = 'rest'
            recommendation = '需要恢复，建议休息或轻松跑'
        
        return {
            'score': round(total_score),
            'status': status,
            'breakdown': scores,
            'recommendation': recommendation,
            'latest_data': latest.to_dict(),
            'training_load': training_load or {},
        }
    
    def get_weekly_trends(self) -> pd.DataFrame:
        """获取周趋势数据"""
        df = self.summary.copy()
        df['week'] = pd.to_datetime(df['date']).dt.isocalendar().week
        
        weekly = df.groupby('week').agg({
            'hrv_mean': 'mean',
            'sleep_duration': 'mean',
            'resting_hr': 'mean'
        }).reset_index()
        
        return weekly


class TrainingPlanner:
    """训练计划生成"""
    
    def __init__(
        self,
        vdot_result: Dict,
        recovery: Dict,
        training_load: Optional[Dict] = None,
        target_half_time: str = '2:15:00',
    ):
        self.vdot = vdot_result
        self.recovery = recovery
        self.training_load = training_load or {}
        self.target_half_time = target_half_time

    @staticmethod
    def _format_pace(minutes_per_km: float) -> str:
        whole_minutes = int(minutes_per_km)
        seconds = int(round((minutes_per_km - whole_minutes) * 60))
        if seconds == 60:
            whole_minutes += 1
            seconds = 0
        return f"{whole_minutes}:{seconds:02d}/km"

    def _target_half_pace(self) -> float:
        target_minutes = VDOTCalculator.time_str_to_minutes(self.target_half_time)
        return target_minutes / VDOTCalculator.RACE_DISTANCES_KM['half']

    def _determine_cycle_phase(self, half_confidence: str, weekly_km: float, status: str) -> Dict:
        """按当前能力和恢复情况给出半马训练周期阶段。"""
        if status == 'rest':
            phase = '恢复周'
            weeks = '1 周'
            summary = '主动恢复，先消化疲劳，再重新进入备赛节奏。'
        elif weekly_km < 20 or half_confidence == 'low':
            phase = '基础期'
            weeks = '4-6 周'
            summary = '建立稳定跑量、轻松跑频率和长跑耐力，为半马专项打地基。'
        elif weekly_km < 35 or half_confidence == 'medium':
            phase = '提升期'
            weeks = '3-4 周'
            summary = '开始加入阈值课和半马配速跑，提升持续输出能力。'
        else:
            phase = '专项期'
            weeks = '2-3 周'
            summary = '围绕目标半马配速做专项训练，强化长时间稳态能力。'

        return {
            'phase': phase,
            'recommended_duration': weeks,
            'summary': summary,
        }

    def _build_cycle_outline(self, current_phase: str, target_half_pace: str) -> list:
        """给出完整的半马训练周期框架。"""
        phases = [
            {
                'phase': '基础期',
                'duration': '4-6 周',
                'goal': '把周跑量逐步拉到可持续水平，长跑建立到 14-18 km。',
                'key_sessions': f'轻松跑为主，每周 1 次节奏跑入门，每周 1 次长跑，长跑配速保持在轻松跑范围。',
            },
            {
                'phase': '提升期',
                'duration': '3-4 周',
                'goal': '提升乳酸阈值与稳定输出能力。',
                'key_sessions': f'每周 1 次阈值跑，1 次半马专项稳态跑，长跑后段可渐进到 {target_half_pace} 附近。',
            },
            {
                'phase': '专项期',
                'duration': '2-3 周',
                'goal': '围绕目标配速适应半马比赛节奏。',
                'key_sessions': f'每周 1 次半马配速跑，1 次长距离渐进跑，目标配速参考 {target_half_pace}。',
            },
            {
                'phase': '减量期',
                'duration': '7-10 天',
                'goal': '保留状态，消除疲劳。',
                'key_sessions': '总量下降 30%-40%，保留少量短节奏和短加速跑，不再追求训练量。',
            },
        ]

        for item in phases:
            item['current'] = item['phase'] == current_phase
        return phases
    
    def generate_weekly_plan(self) -> Dict:
        """生成下周训练计划"""
        
        recovery_score = self.recovery.get('score', 50)
        status = self.recovery.get('status', 'caution')
        
        # 根据恢复状态调整强度
        if status == 'ready':
            easy_days = 3
            hard_days = 2
            long_run = '正常长距离'
        elif status == 'caution':
            easy_days = 4
            hard_days = 1
            long_run = '缩短长距离'
        else:  # rest
            easy_days = 5
            hard_days = 0
            long_run = '轻松慢跑或休息'
        
        # 配速区间 (基于 VDOT，默认40)
        vdot = self.vdot.get('vdot') or 40
        weekly_km = self.training_load.get('distance_km', 0.0)
        long_run_km = min(max(round(weekly_km * 0.3), 10), 28) if weekly_km else 14
        half_confidence = self.vdot.get('half_marathon_confidence', {}).get('level', 'low')
        target_half_pace_value = self._target_half_pace()
        target_half_pace = self._format_pace(target_half_pace_value)
        cycle_phase = self._determine_cycle_phase(half_confidence, weekly_km, status)

        easy_low = 5.6 + (50 - vdot) * 0.05
        easy_high = easy_low + 0.5
        tempo = 4.25 + (50 - vdot) * 0.04
        interval = 3.85 + (50 - vdot) * 0.03
        half_marathon = 4.45 + (50 - vdot) * 0.045

        easy_pace = f"{self._format_pace(easy_low)}-{self._format_pace(easy_high)}"
        tempo_pace = f"{self._format_pace(tempo)}-{self._format_pace(tempo + 0.15)}"
        interval_pace = f"{self._format_pace(interval)}-{self._format_pace(interval + 0.12)}"
        half_pace = f"{self._format_pace(half_marathon)}-{self._format_pace(half_marathon + 0.1)}"

        focus = f"{cycle_phase['phase']}重点周"
        if cycle_phase['phase'] == '恢复周':
            focus = '恢复优先周，暂停半马专项刺激'
        elif cycle_phase['phase'] == '基础期':
            focus = '半马基础期，先稳住跑量和有氧能力'
        elif cycle_phase['phase'] == '提升期':
            focus = '半马提升期，开始加入专项配速和渐进长跑'
        elif cycle_phase['phase'] == '专项期':
            focus = '半马专项期，重点提升乳酸阈值和长距离耐力'

        suggestions = []
        if status == 'ready':
            suggestions.append('本周可安排 1 次阈值课和 1 次长跑专项课，质量课之间至少间隔 48 小时。')
        elif status == 'caution':
            suggestions.append('保留 1 次半马专项课即可，其余以轻松跑和恢复为主。')
        else:
            suggestions.append('暂停质量课 2-3 天，优先补眠、补碳水并控制总量。')

        if self.recovery.get('breakdown', {}).get('sleep', 50) < 70:
            suggestions.append('最近睡眠得分偏低，先把睡眠拉回 7-8 小时再提高训练刺激。')
        if self.recovery.get('breakdown', {}).get('hrv', 50) < 60:
            suggestions.append('HRV 低于基线，下一次长跑建议缩短 20%-30%。')
        if self.training_load.get('distance_km', 0) > 0:
            suggestions.append(f"近 7 天跑量约 {self.training_load['distance_km']} km，下周总量建议控制在此基础上上下 10% 内。")
        if half_confidence == 'low':
            suggestions.append('半马预测目前主要由较短距离成绩外推，建议先把长跑提升到 16-18 km。')
        else:
            suggestions.append(f"半马目标配速可先参考 {half_pace}，专项课以可控、稳定为主，不追求每次都跑到极限。")
        suggestions.append(f"你的目标半马完赛时间是 {self.target_half_time}，对应比赛均配约 {target_half_pace}。")
        if cycle_phase['phase'] == '基础期':
            suggestions.append('当前优先把周跑频率和长跑稳定下来，不急着频繁跑目标配速。')
        elif cycle_phase['phase'] == '提升期':
            suggestions.append('每周加入 1 次 4-6 km 的半马配速稳态跑，建立对比赛节奏的熟悉度。')
        elif cycle_phase['phase'] == '专项期':
            suggestions.append('长跑后段可加入 4-6 km 接近目标半马配速的渐进段，模拟比赛后半程。')
        elif cycle_phase['phase'] == '恢复周':
            suggestions.append('这一周先恢复，等睡眠和 HRV 回升后再继续推进半马专项。')

        if half_confidence == 'high' and status == 'ready':
            tuesday_workout = f'阈值跑 3x2km @{tempo_pace}，组间慢跑 2 分钟'
            thursday_workout = f'半马配速跑 8-10km @{half_pace}'
            sunday_workout = f'{long_run} {max(long_run_km, 18)}-{max(long_run_km, 18) + 4}km，后段 4-6km 渐进到 @{half_pace}'
        elif half_confidence == 'medium':
            tuesday_workout = f'节奏跑 20-30 分钟 @{tempo_pace}'
            thursday_workout = f'专项稳态跑 5-6km @{half_pace}'
            sunday_workout = f'{long_run} {max(long_run_km, 16)}-{max(long_run_km, 16) + 2}km @{easy_pace}'
        else:
            tuesday_workout = f'轻松跑 5-6km @{easy_pace}，结束后加 6 组加速跑'
            thursday_workout = f'节奏跑 15-20 分钟 @{tempo_pace}' if hard_days >= 1 else f'轻松跑 6km @{easy_pace}'
            sunday_workout = f'{long_run} {max(long_run_km, 14)}-{max(long_run_km, 14) + 2}km @{easy_pace}'
        
        plan = {
            'recovery_status': status,
            'recovery_score': recovery_score,
            'vdot': vdot,
            'focus': focus,
            'weekly_volume_km': weekly_km,
            'goal_half_time': self.target_half_time,
            'goal_half_pace': target_half_pace,
            'cycle_phase': cycle_phase,
            'cycle_outline': self._build_cycle_outline(cycle_phase['phase'], target_half_pace),
            'half_marathon_confidence': self.vdot.get('half_marathon_confidence', {}),
            'weekly_structure': {
                '周一': '休息或交叉训练',
                '周二': tuesday_workout if hard_days >= 1 else f'轻松跑 5km @{easy_pace}',
                '周三': f'轻松跑 8km @{easy_pace}',
                '周四': thursday_workout if hard_days >= 1 else f'轻松跑 6km @{easy_pace}',
                '周五': '休息',
                '周六': f'恢复跑 5-6km @{easy_pace}',
                '周日': sunday_workout
            },
            'target_paces': {
                '轻松跑': easy_pace,
                '节奏跑': tempo_pace,
                '间歇跑': interval_pace,
                '半马配速': half_pace,
            },
            'race_predictions': self.vdot.get('predictions', {}),
            'suggestions': suggestions,
        }
        
        return plan


if __name__ == '__main__':
    # 测试
    calc = VDOTCalculator()
    
    # 测试 VDOT 计算
    vdot = calc.calculate_vdot(10, 50)  # 10K 50分钟
    print(f"VDOT for 10K@50min: {vdot}")
    print(f"Predictions: {calc.predict_race_times(vdot)}")
