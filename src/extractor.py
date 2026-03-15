"""
Data Extractor
从解析后的数据中提取关键指标
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Tuple


class HealthDataExtractor:
    """提取并计算关键健康指标"""
    
    def __init__(self, parsed_data: Dict[str, pd.DataFrame]):
        self.data = parsed_data

    @staticmethod
    def _window_start(df: pd.DataFrame, days: int, date_col: str = 'start_date') -> pd.Timestamp:
        """按自然日计算窗口起点，基于数据中的最新日期而不是运行时刻。"""
        if df.empty or date_col not in df.columns:
            return pd.NaT

        latest = pd.to_datetime(df[date_col], errors='coerce').max()
        if pd.isna(latest):
            return pd.NaT

        return latest.normalize() - pd.Timedelta(days=max(days - 1, 0))

    def _filter_recent_days(self, df: pd.DataFrame, days: int, date_col: str = 'start_date') -> pd.DataFrame:
        """筛选最近 N 个自然日，避免被当前时刻的小时分钟截断。"""
        cutoff = self._window_start(df, days, date_col)
        if pd.isna(cutoff):
            return df.iloc[0:0].copy()

        filtered = df[pd.to_datetime(df[date_col], errors='coerce') >= cutoff].copy()
        return filtered

    @staticmethod
    def _normalize_sleep_stage(value) -> str:
        """兼容 Apple Health 不同版本的睡眠阶段编码。"""
        if pd.isna(value):
            return ''

        value_str = str(value).strip()
        numeric_map = {
            '0': 'in_bed',
            '1': 'asleep',
            '2': 'awake',
            '3': 'core',
            '4': 'deep',
            '5': 'rem',
        }
        if value_str in numeric_map:
            return numeric_map[value_str]

        normalized = value_str.lower()
        if 'inbed' in normalized:
            return 'in_bed'
        if 'awake' in normalized:
            return 'awake'
        if 'asleepdeep' in normalized or normalized.endswith('deep'):
            return 'deep'
        if 'asleeprem' in normalized or normalized.endswith('rem'):
            return 'rem'
        if 'asleepcore' in normalized or normalized.endswith('core'):
            return 'core'
        if 'asleep' in normalized:
            return 'asleep'
        return ''
        
    def extract_running_workouts(self, days: int = 90) -> pd.DataFrame:
        """
        提取跑步训练数据
        
        Args:
            days: 最近多少天的数据
        """
        df = self.data['workouts'].copy()
        
        # 筛选跑步 (Apple Health uses HKWorkoutActivityTypeRunning)
        running_mask = df['type'].str.contains('Running|跑步', case=False, na=False)
        df = df[running_mask].copy()
        
        # 筛选时间范围
        df = self._filter_recent_days(df, days, 'start_date')
        
        # 转换数值列
        numeric_cols = ['HeartRate_avg', 'DistanceWalkingRunning_avg']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 计算配速 (min/km)
        # duration 单位检查: Apple Health 导出可能是 min 或 sec
        if len(df) > 0 and df['duration_unit'].iloc[0] == 'min':
            df['duration_min'] = df['duration']  # 已经是分钟
        else:
            df['duration_min'] = df['duration'] / 60  # 秒转分钟
            
        # 距离数据: 优先用 sum (km), 其次用 avg (m)
        # Apple Health 列名保持完整 HKQuantityTypeIdentifier 前缀
        if 'HKQuantityTypeIdentifierDistanceWalkingRunning_sum' in df.columns:
            df['distance_km'] = pd.to_numeric(df['HKQuantityTypeIdentifierDistanceWalkingRunning_sum'], errors='coerce')  # 已经是 km
        elif 'HKQuantityTypeIdentifierDistanceWalkingRunning_avg' in df.columns:
            df['distance_km'] = pd.to_numeric(df['HKQuantityTypeIdentifierDistanceWalkingRunning_avg'], errors='coerce') / 1000  # 米转公里
        
        # 计算配速
        if 'distance_km' in df.columns:
            mask = df['distance_km'] > 0
            df.loc[mask, 'pace_min_per_km'] = df.loc[mask, 'duration_min'] / df.loc[mask, 'distance_km']
        
        # 添加日期列
        df['date'] = df['start_date'].dt.date
        
        return df.sort_values('start_date')
    
    def extract_sleep_summary(self, days: int = 30) -> pd.DataFrame:
        """
        提取睡眠汇总数据
        """
        df = self.data['sleep'].copy()
        
        df = self._filter_recent_days(df, days, 'start_date')
        
        # 跨午夜睡眠归到醒来的那一天，便于和恢复状态对齐。
        df['date'] = df['end_date'].dt.date
        df['sleep_stage'] = df['value'].apply(self._normalize_sleep_stage)
        
        # 计算睡眠时长
        df['duration_hours'] = (df['end_date'] - df['start_date']).dt.total_seconds() / 3600
        
        # 按天汇总
        asleep_mask = df['sleep_stage'].isin(['asleep', 'core', 'deep', 'rem'])
        daily_sleep = (
            df.groupby('date', as_index=False)
            .agg(time_in_bed=('duration_hours', 'sum'))
        )
        sleep_duration = (
            df[asleep_mask]
            .groupby('date', as_index=False)
            .agg(sleep_duration=('duration_hours', 'sum'))
        )
        daily_sleep = daily_sleep.merge(sleep_duration, on='date', how='left')
        daily_sleep['sleep_duration'] = daily_sleep['sleep_duration'].fillna(0)

        return daily_sleep
    
    def extract_hrv_summary(self, days: int = 30) -> pd.DataFrame:
        """
        提取 HRV 汇总（夜间平均）
        """
        df = self.data['hrv'].copy()
        
        df = self._filter_recent_days(df, days, 'start_date')
        
        df['date'] = df['start_date'].dt.date
        df['hrv_ms'] = pd.to_numeric(df['value'], errors='coerce')
        
        # 按天平均
        daily_hrv = df.groupby('date').agg({
            'hrv_ms': ['mean', 'std', 'min', 'max', 'count']
        }).reset_index()
        
        daily_hrv.columns = ['date', 'hrv_mean', 'hrv_std', 'hrv_min', 'hrv_max', 'hrv_samples']
        
        return daily_hrv
    
    def extract_resting_hr(self, days: int = 30) -> pd.DataFrame:
        """
        提取静息心率
        """
        df = self.data['resting_hr'].copy()
        
        df = self._filter_recent_days(df, days, 'start_date')
        
        df['date'] = df['start_date'].dt.date
        df['resting_hr'] = pd.to_numeric(df['value'], errors='coerce')
        
        return df[['date', 'resting_hr']].drop_duplicates('date')
    
    def get_daily_summary(self, days: int = 30) -> pd.DataFrame:
        """
        合并所有指标的每日汇总
        """
        sleep = self.extract_sleep_summary(days)
        hrv = self.extract_hrv_summary(days)
        resting_hr = self.extract_resting_hr(days)
        
        # 合并
        summary = sleep.merge(hrv, on='date', how='outer')
        summary = summary.merge(resting_hr, on='date', how='outer')
        
        # 计算睡眠效率
        if 'time_in_bed' in summary.columns and 'sleep_duration' in summary.columns:
            summary['sleep_efficiency'] = summary['sleep_duration'] / summary['time_in_bed'] * 100
        
        # 计算 7 天滚动平均
        summary = summary.sort_values('date')
        for col in ['hrv_mean', 'resting_hr', 'sleep_duration']:
            if col in summary.columns:
                summary[f'{col}_7d_avg'] = summary[col].rolling(7, min_periods=1).mean()
        
        return summary


if __name__ == '__main__':
    # 测试
    from parser import HealthDataParser
    
    parser = HealthDataParser('../../data/export.xml')
    data = parser.parse()
    
    extractor = HealthDataExtractor(data)
    
    print("Running workouts:")
    runs = extractor.extract_running_workouts()
    print(runs[['date', 'distance_km', 'duration_min', 'pace_min_per_km', 'HeartRate_avg']].head())
    
    print("\nDaily summary:")
    summary = extractor.get_daily_summary()
    print(summary.head())
