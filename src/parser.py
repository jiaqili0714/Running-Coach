"""
Apple Health XML Parser
解析 export.xml 提取原始数据
"""

import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Optional
import pandas as pd


class HealthDataParser:
    """解析 Apple Health 导出数据"""
    
    def __init__(self, xml_path: str):
        self.xml_path = xml_path
        self.ns = {'': 'urn:com.apple.health'}  # HealthKit namespace
        
    def parse(self) -> Dict[str, pd.DataFrame]:
        """
        解析 XML，按类型返回 DataFrame
        
        Returns:
            Dict with keys: workouts, sleep, hrv, heart_rate, etc.
        """
        print(f"Parsing {self.xml_path}...")
        
        context = ET.iterparse(self.xml_path, events=('end',))
        context = iter(context)
        event, root = next(context)
        
        records = []
        workouts = []
        
        for event, elem in context:
            if elem.tag == 'Record':
                records.append(self._parse_record(elem))
                elem.clear()
                root.clear()
            elif elem.tag == 'Workout':
                workouts.append(self._parse_workout(elem))
                elem.clear()
                root.clear()
        
        # 转换为 DataFrame 并分类
        df_records = pd.DataFrame(records)
        df_workouts = pd.DataFrame(workouts)
        
        return {
            'workouts': df_workouts,
            'sleep': self._extract_sleep(df_records),
            'hrv': self._extract_hrv(df_records),
            'heart_rate': self._extract_heart_rate(df_records),
            'resting_hr': self._extract_resting_hr(df_records),
            'raw_records': df_records
        }
    
    def _parse_record(self, elem: ET.Element) -> Dict:
        """解析单个 Record 元素"""
        return {
            'type': elem.get('type', ''),
            'source': elem.get('sourceName', ''),
            'value': elem.get('value', ''),
            'unit': elem.get('unit', ''),
            'start_date': self._parse_date(elem.get('startDate', '')),
            'end_date': self._parse_date(elem.get('endDate', '')),
            'creation_date': self._parse_date(elem.get('creationDate', '')),
        }
    
    def _parse_workout(self, elem: ET.Element) -> Dict:
        """解析 Workout 元素"""
        workout = {
            'type': elem.get('workoutActivityType', ''),
            'duration': float(elem.get('duration', 0)),
            'duration_unit': elem.get('durationUnit', ''),
            'start_date': self._parse_date(elem.get('startDate', '')),
            'end_date': self._parse_date(elem.get('endDate', '')),
            'source': elem.get('sourceName', ''),
        }
        
        # 提取 workout 统计数据
        for stat in elem.findall('.//WorkoutStatistics'):
            stat_type = stat.get('type', '').split('.')[-1]
            # Apple Health uses 'sum' for distance/energy, 'average' for heart rate
            if stat.get('sum'):
                workout[f'{stat_type}_sum'] = stat.get('sum', None)
            if stat.get('average'):
                workout[f'{stat_type}_avg'] = stat.get('average', None)
            if stat.get('minimum'):
                workout[f'{stat_type}_min'] = stat.get('minimum', None)
            if stat.get('maximum'):
                workout[f'{stat_type}_max'] = stat.get('maximum', None)
        
        # 提取距离（跑步关键数据）
        for event in elem.findall('.//WorkoutEvent'):
            if event.get('type') == 'HKWorkoutEventTypeLap':
                workout['lap_distance'] = event.get('duration', None)
        
        return workout
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """解析 Apple Health 日期格式"""
        if not date_str:
            return None
        try:
            # Apple format: 2024-01-15 08:30:00 -0500
            parsed = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S %z')
            return parsed.replace(tzinfo=None)
        except ValueError:
            try:
                return datetime.strptime(date_str[:19], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                return None
    
    def _extract_sleep(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取睡眠数据"""
        sleep_types = [
            'HKCategoryTypeIdentifierSleepAnalysis',
            'HKCategoryTypeIdentifierAsleep',
            'HKCategoryTypeIdentifierInBed'
        ]
        mask = df['type'].str.contains('Sleep', case=False, na=False)
        return df[mask].copy()
    
    def _extract_hrv(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取 HRV 数据"""
        mask = df['type'].str.contains('HeartRateVariability', case=False, na=False)
        return df[mask].copy()
    
    def _extract_heart_rate(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取心率数据"""
        mask = df['type'].str.contains('HeartRate$', case=False, na=False, regex=True)
        return df[mask].copy()
    
    def _extract_resting_hr(self, df: pd.DataFrame) -> pd.DataFrame:
        """提取静息心率"""
        mask = df['type'].str.contains('RestingHeartRate', case=False, na=False)
        return df[mask].copy()


if __name__ == '__main__':
    # 测试用
    import sys
    if len(sys.argv) > 1:
        parser = HealthDataParser(sys.argv[1])
        data = parser.parse()
        for key, df in data.items():
            print(f"\n{key}: {len(df)} records")
            if len(df) > 0:
                print(df.head(2))
