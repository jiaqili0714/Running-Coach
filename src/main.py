"""
Main Pipeline
一键运行完整分析流程
"""

import os
import sys
import argparse
from pathlib import Path

from parser import HealthDataParser
from extractor import HealthDataExtractor
from analyzer import VDOTCalculator, RecoveryAnalyzer, TrainingPlanner
from reporter import HealthReporter

TARGET_HALF_TIME = '2:15:00'
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_PATH = PROJECT_ROOT / 'data' / 'export.xml'
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / 'output'


def main():
    parser = argparse.ArgumentParser(description='Apple Health 数据分析 Pipeline')
    parser.add_argument('--data', '-d', default=str(DEFAULT_DATA_PATH),
                        help='Apple Health 导出文件路径')
    parser.add_argument('--output', '-o', default=str(DEFAULT_OUTPUT_PATH),
                        help='输出目录')
    parser.add_argument('--days', type=int, default=90,
                        help='分析最近多少天的数据')
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not os.path.exists(args.data):
        print(f"❌ 错误: 找不到数据文件 {args.data}")
        print("\n请先导出 Apple Health 数据:")
        print("1. iPhone: 设置 → Health → 数据访问与设备 → 导出所有健康数据")
        print("2. 将 export.zip 解压到 ./data/ 目录")
        sys.exit(1)
    
    # 创建输出目录
    os.makedirs(args.output, exist_ok=True)
    
    print("🚀 启动 Apple Health Pipeline...")
    print(f"📁 数据文件: {args.data}")
    print(f"📊 分析天数: {args.days}")
    print(f"🎯 半马目标: {TARGET_HALF_TIME}")
    
    # Step 1: 解析 XML
    print("\n1️⃣ 解析 Health 数据...")
    health_parser = HealthDataParser(args.data)
    parsed_data = health_parser.parse()
    
    print(f"   ✓ Workouts: {len(parsed_data['workouts'])} 条")
    print(f"   ✓ Sleep: {len(parsed_data['sleep'])} 条")
    print(f"   ✓ HRV: {len(parsed_data['hrv'])} 条")
    print(f"   ✓ Heart Rate: {len(parsed_data['heart_rate'])} 条")
    
    # Step 2: 提取关键指标
    print("\n2️⃣ 提取关键指标...")
    extractor = HealthDataExtractor(parsed_data)
    
    running_data = extractor.extract_running_workouts(args.days)
    daily_summary = extractor.get_daily_summary(args.days)
    
    print(f"   ✓ 跑步记录: {len(running_data)} 次")
    if len(running_data) > 0:
        print(f"   ✓ 跑步数据列: {list(running_data.columns)}")
        print(f"   ✓ 样例数据: {running_data.iloc[0].to_dict()}")
    print(f"   ✓ 每日汇总: {len(daily_summary)} 天")
    
    # Step 3: 分析
    print("\n3️⃣ 分析表现和恢复...")
    
    # VDOT 计算
    vdot_calc = VDOTCalculator()
    vdot_result = vdot_calc.estimate_from_recent_runs(running_data)
    
    if vdot_result['vdot']:
        print(f"   ✓ 估算 VDOT: {vdot_result['vdot']}")
        print(f"   ✓ 半马预测: {vdot_result['predictions'].get('half', 'N/A')}")
        print(f"   ✓ 半马可信度: {vdot_result.get('half_marathon_confidence', {}).get('level', 'N/A')}")
        print(f"   ✓ 全马预测: {vdot_result['predictions'].get('marathon', 'N/A')}")
    else:
        print("   ⚠️ 跑步数据不足，无法估算 VDOT")
    
    # 恢复分析
    recovery_analyzer = RecoveryAnalyzer(daily_summary)
    training_load = recovery_analyzer.summarize_training_load(running_data, days=7)
    recovery = recovery_analyzer.calculate_recovery_score(training_load=training_load)
    
    if recovery['score']:
        print(f"   ✓ 恢复评分: {recovery['score']}/100 ({recovery['status']})")
        if training_load['runs'] > 0:
            print(f"   ✓ 近7天跑量: {training_load['distance_km']} km / {training_load['runs']} 次")
    else:
        print("   ⚠️ 健康数据不足，无法计算恢复评分")
    
    # Step 4: 生成训练计划
    print("\n4️⃣ 生成训练计划...")
    planner = TrainingPlanner(
        vdot_result,
        recovery,
        training_load=training_load,
        target_half_time=TARGET_HALF_TIME,
    )
    training_plan = planner.generate_weekly_plan()
    
    # Step 5: 生成报告
    print("\n5️⃣ 生成报告...")
    reporter = HealthReporter(args.output)
    
    excel_path = reporter.create_excel_dashboard(
        daily_summary, running_data, vdot_result, recovery
    )
    print(f"   ✓ Excel 报告: {excel_path}")
    
    md_path = reporter.create_markdown_report(
        vdot_result, recovery, training_plan
    )
    print(f"   ✓ Markdown 报告: {md_path}")

    html_path = reporter.create_html_dashboard(
        daily_summary, running_data, vdot_result, recovery, training_plan
    )
    print(f"   ✓ HTML Dashboard: {html_path}")

    html_en_path = reporter.create_html_dashboard_en(
        daily_summary, running_data, vdot_result, recovery, training_plan
    )
    print(f"   ✓ English Dashboard: {html_en_path}")
    
    print("\n✅ Pipeline 完成!")
    print(f"\n输出文件:")
    print(f"  📊 {excel_path}")
    print(f"  📝 {md_path}")
    print(f"  🌐 {html_path}")
    print(f"  🌍 {html_en_path}")


if __name__ == '__main__':
    main()
