"""
数据预处理执行脚本
用法: python run_preprocessing.py [--dry-run] [--city 城市名]
"""

import sys
import json
import argparse

from app import create_app


def main():
    parser = argparse.ArgumentParser(description='数据预处理')
    parser.add_argument('--dry-run', action='store_true', help='试运行（不写回数据库）')
    parser.add_argument('--city', type=str, default=None, help='指定城市（默认全部）')
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        from app.preprocessing.pipeline import PreprocessingPipeline

        pipeline = PreprocessingPipeline()
        report = pipeline.run(city=args.city, dry_run=args.dry_run)

        print("\n" + "=" * 60)
        print("  数据预处理报告")
        print("=" * 60)
        print(f"  原始记录数:     {report.get('原始记录数', 0):,}")
        print(f"  清洗移除数:     {report.get('清洗移除数', 0):,}")
        print(f"  清洗后记录数:   {report.get('清洗后记录数', 0):,}")
        print(f"  最终记录数:     {report.get('最终记录数', 0):,}")
        print(f"  城市数:         {report.get('城市数', 0)}")

        before_score = report.get('预处理前质量', {}).get('数据质量评分', 'N/A')
        after_score = report.get('预处理后质量', {}).get('评分', 'N/A')
        print(f"\n  质量评分: {before_score} → {after_score}")

        fill_stats = report.get('缺失值填充统计', {})
        if fill_stats:
            print(f"\n  缺失值填充:")
            for col, stats in fill_stats.items():
                print(f"    {col.upper()}: 原始缺失 {stats.get('原始缺失',0)}, 插值填充 {stats.get('插值填充',0)}")

        outlier_stats = report.get('异常值处理统计', {})
        if outlier_stats:
            print(f"\n  异常值处理:")
            for col, count in outlier_stats.items():
                print(f"    {col.upper()}: {count} 个异常值")

        print(f"\n  数据库更新数:   {report.get('数据库更新数', 0):,}")
        print("=" * 60)

        if args.dry_run:
            print("\n  [试运行模式] 未实际写入数据库")
            print("  去掉 --dry-run 参数以正式执行预处理")


if __name__ == '__main__':
    main()
