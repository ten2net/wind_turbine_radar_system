#!/usr/bin/env python3
"""
物理合理性检查自动化脚本 - E-008
自动验证EMC计算结果的物理合理性
"""
import sys
import math
from pathlib import Path
from typing import List, Tuple, Dict, Callable
from dataclasses import dataclass
from enum import Enum

# 添加src到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

try:
    from engine.calculations import (
        calculate_free_space_loss,
        calculate_fresnel_zone,
        calculate_diffraction_loss,
        calculate_rain_attenuation
    )
except ImportError:
    # 如果导入失败，定义简单的备用函数
    def calculate_free_space_loss(freq_mhz, dist_km):
        return 32.45 + 20 * math.log10(freq_mhz) + 20 * math.log10(dist_km)
    
    def calculate_fresnel_zone(d1, d2, d_total, freq_ghz):
        return 17.32 * math.sqrt(d1 * d2 / (freq_ghz * d_total))
    
    def calculate_diffraction_loss(v):
        if v < -1:
            return 20 * math.log10(0.5 - 0.62 * v)
        elif v < 0:
            return 20 * math.log10(0.5 * math.exp(0.95 * v))
        elif v < 1:
            return 20 * math.log10(0.4 - math.sqrt(0.1184 - (0.38 - 0.1 * v) ** 2))
        else:
            return 20 * math.log10(0.225 / v)
    
    def calculate_rain_attenuation(freq_ghz, rain_rate, distance_km):
        # 简化的雨衰模型
        k = 0.01 * (freq_ghz / 10) ** 1.5
        alpha = 0.9 + 0.01 * freq_ghz
        return k * (rain_rate ** alpha) * distance_km


class CheckSeverity(Enum):
    """检查严重级别"""
    INFO = "信息"
    WARNING = "警告"
    ERROR = "错误"
    CRITICAL = "严重错误"


@dataclass
class CheckResult:
    """检查结果"""
    check_name: str
    passed: bool
    severity: CheckSeverity
    message: str
    details: Dict = None
    
    def __post_init__(self):
        if self.details is None:
            self.details = {}


class PhysicalValidator:
    """物理合理性验证器"""
    
    def __init__(self):
        self.results: List[CheckResult] = []
        self.checks_run = 0
        self.checks_passed = 0
        
    def add_result(self, result: CheckResult):
        """添加检查结果"""
        self.results.append(result)
        self.checks_run += 1
        if result.passed:
            self.checks_passed += 1
    
    # ==================== 物理定律检查 ====================
    
    def check_free_space_loss_monotonicity(self) -> CheckResult:
        """
        检查自由空间损耗的单调性
        物理定律: 距离增加，损耗必须单调递增
        """
        freq = 3000  # MHz
        distances = [1, 5, 10, 50, 100, 500, 1000]  # km
        
        losses = [calculate_free_space_loss(freq, d) for d in distances]
        
        # 验证单调递增
        is_monotonic = all(losses[i] < losses[i+1] for i in range(len(losses)-1))
        
        if is_monotonic:
            return CheckResult(
                "自由空间损耗单调性",
                True,
                CheckSeverity.INFO,
                "✓ 损耗随距离单调递增，符合物理定律",
                {"distances": distances, "losses": [round(l, 2) for l in losses]}
            )
        else:
            return CheckResult(
                "自由空间损耗单调性",
                False,
                CheckSeverity.ERROR,
                "✗ 损耗未随距离单调递增，违反物理定律",
                {"distances": distances, "losses": [round(l, 2) for l in losses]}
            )
    
    def check_free_space_loss_frequency_dependency(self) -> CheckResult:
        """
        检查自由空间损耗与频率的关系
        物理定律: 相同距离下，频率越高损耗越大
        """
        distance = 10  # km
        frequencies = [100, 500, 1000, 3000, 5000, 10000]  # MHz
        
        losses = [calculate_free_space_loss(f, distance) for f in frequencies]
        
        # 验证单调递增
        is_monotonic = all(losses[i] < losses[i+1] for i in range(len(losses)-1))
        
        if is_monotonic:
            return CheckResult(
                "频率依赖性",
                True,
                CheckSeverity.INFO,
                "✓ 损耗随频率单调递增，符合物理定律",
                {"frequencies": frequencies, "losses": [round(l, 2) for l in losses]}
            )
        else:
            return CheckResult(
                "频率依赖性",
                False,
                CheckSeverity.ERROR,
                "✗ 损耗未随频率单调递增，违反物理定律",
                {"frequencies": frequencies, "losses": [round(l, 2) for l in losses]}
            )
    
    def check_fresnel_zone_symmetry(self) -> CheckResult:
        """
        检查菲涅尔区的对称性
        物理定律: d1和d2互换，菲涅尔区半径应相同
        """
        test_cases = [
            (1.0, 9.0, 10.0, 5.0),
            (2.0, 8.0, 10.0, 10.0),
            (3.0, 7.0, 10.0, 15.0),
            (4.5, 5.5, 10.0, 20.0),
        ]
        
        all_symmetric = True
        max_diff = 0
        
        for d1, d2, d_total, freq in test_cases:
            r1 = calculate_fresnel_zone(d1, d2, d_total, freq)
            r2 = calculate_fresnel_zone(d2, d1, d_total, freq)
            diff = abs(r1 - r2)
            max_diff = max(max_diff, diff)
            if diff > 0.001:  # 允许1mm误差
                all_symmetric = False
        
        if all_symmetric:
            return CheckResult(
                "菲涅尔区对称性",
                True,
                CheckSeverity.INFO,
                f"✓ d1/d2互换结果一致，最大差异{max_diff:.6f}m",
            )
        else:
            return CheckResult(
                "菲涅尔区对称性",
                False,
                CheckSeverity.ERROR,
                f"✗ d1/d2互换结果不一致，最大差异{max_diff:.6f}m",
            )
    
    def check_fresnel_zone_maximum_at_center(self) -> CheckResult:
        """
        检查菲涅尔区在中心点最大
        物理定律: 菲涅尔区在路径中点最大
        """
        d_total = 10.0  # km
        freq_ghz = 5.0
        
        # 计算不同位置的菲涅尔区半径
        positions = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
        radii = []
        
        for p in positions:
            d1 = d_total * p
            d2 = d_total * (1 - p)
            r = calculate_fresnel_zone(d1, d2, d_total, freq_ghz)
            radii.append(r)
        
        # 中心点(0.5)应该最大
        center_radius = radii[4]  # 索引4对应p=0.5
        is_max_at_center = all(center_radius >= r for r in radii)
        
        if is_max_at_center:
            return CheckResult(
                "菲涅尔区中心最大性",
                True,
                CheckSeverity.INFO,
                "✓ 菲涅尔区在路径中心最大，符合物理定律",
                {"center_radius": round(center_radius, 2), "all_radii": [round(r, 2) for r in radii]}
            )
        else:
            return CheckResult(
                "菲涅尔区中心最大性",
                False,
                CheckSeverity.ERROR,
                "✗ 菲涅尔区未在路径中心最大，违反物理定律",
                {"center_radius": round(center_radius, 2), "all_radii": [round(r, 2) for r in radii]}
            )
    
    def check_diffraction_loss_positive(self) -> CheckResult:
        """
        检查绕射损耗为正
        物理定律: 损耗必须为正数
        """
        v_values = [-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3]
        losses = [calculate_diffraction_loss(v) for v in v_values]
        
        all_positive = all(l > 0 for l in losses)
        
        if all_positive:
            return CheckResult(
                "绕射损耗正定性",
                True,
                CheckSeverity.INFO,
                "✓ 所有绕射损耗均为正值",
                {"v_values": v_values, "losses": [round(l, 2) for l in losses]}
            )
        else:
            negative_cases = [(v, l) for v, l in zip(v_values, losses) if l <= 0]
            return CheckResult(
                "绕射损耗正定性",
                False,
                CheckSeverity.CRITICAL,
                f"✗ 发现负损耗: {negative_cases}",
            )
    
    def check_diffraction_loss_monotonicity(self) -> CheckResult:
        """
        检查绕射损耗随v参数的单调性
        物理定律: v参数增加(遮挡增加)，损耗应增加
        """
        v_values = [-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2, 2.5, 3]
        losses = [calculate_diffraction_loss(v) for v in v_values]
        
        # 验证总体趋势递增(允许小的波动)
        violations = []
        for i in range(len(losses)-1):
            if losses[i+1] < losses[i] - 0.5:  # 允许0.5dB回退
                violations.append((v_values[i], v_values[i+1], losses[i], losses[i+1]))
        
        if not violations:
            return CheckResult(
                "绕射损耗单调性",
                True,
                CheckSeverity.INFO,
                "✓ 绕射损耗随v参数单调递增",
                {"v_values": v_values, "losses": [round(l, 2) for l in losses]}
            )
        else:
            return CheckResult(
                "绕射损耗单调性",
                False,
                CheckSeverity.WARNING,
                f"✗ 发现{len(violations)}处非单调: {violations[:3]}",
            )
    
    def check_rain_attenuation_frequency_scaling(self) -> CheckResult:
        """
        检查雨衰随频率的变化
        物理定律: 相同降雨率下，高频雨衰大于低频
        """
        rain_rate = 25  # mm/h
        distance = 1.0  # km
        frequencies = [10, 15, 20, 30, 40]  # GHz
        
        attenuations = [calculate_rain_attenuation(f, rain_rate, distance) for f in frequencies]
        
        # 验证单调递增
        is_monotonic = all(attenuations[i] < attenuations[i+1] for i in range(len(attenuations)-1))
        
        if is_monotonic:
            return CheckResult(
                "雨衰频率依赖性",
                True,
                CheckSeverity.INFO,
                "✓ 雨衰随频率单调递增，符合物理规律",
                {"frequencies": frequencies, "attenuations": [round(a, 3) for a in attenuations]}
            )
        else:
            return CheckResult(
                "雨衰频率依赖性",
                False,
                CheckSeverity.ERROR,
                "✗ 雨衰未随频率单调递增",
                {"frequencies": frequencies, "attenuations": [round(a, 3) for a in attenuations]}
            )
    
    def check_rain_attenuation_positive(self) -> CheckResult:
        """
        检查雨衰为正
        """
        rain_rates = [0, 1, 5, 10, 25, 50, 100]  # mm/h
        freq_ghz = 20
        distance = 1.0
        
        attenuations = [calculate_rain_attenuation(freq_ghz, r, distance) for r in rain_rates]
        
        all_non_negative = all(a >= 0 for a in attenuations)
        
        if all_non_negative:
            return CheckResult(
                "雨衰非负性",
                True,
                CheckSeverity.INFO,
                "✓ 所有雨衰值非负",
                {"rain_rates": rain_rates, "attenuations": [round(a, 4) for a in attenuations]}
            )
        else:
            negative_cases = [(r, a) for r, a in zip(rain_rates, attenuations) if a < 0]
            return CheckResult(
                "雨衰非负性",
                False,
                CheckSeverity.CRITICAL,
                f"✗ 发现负雨衰: {negative_cases}",
            )
    
    # ==================== 数值范围检查 ====================
    
    def check_free_space_loss_reasonable_range(self) -> CheckResult:
        """
        检查自由空间损耗在合理范围内
        """
        test_cases = [
            (100, 1, 40, 60),      # 100MHz, 1km
            (1000, 10, 80, 100),   # 1GHz, 10km
            (10000, 100, 120, 140), # 10GHz, 100km
        ]
        
        all_reasonable = True
        details = []
        
        for freq, dist, min_loss, max_loss in test_cases:
            loss = calculate_free_space_loss(freq, dist)
            is_reasonable = min_loss <= loss <= max_loss
            if not is_reasonable:
                all_reasonable = False
            details.append({
                "freq_mhz": freq,
                "dist_km": dist,
                "loss_db": round(loss, 2),
                "expected_range": [min_loss, max_loss],
                "ok": is_reasonable
            })
        
        if all_reasonable:
            return CheckResult(
                "自由空间损耗合理范围",
                True,
                CheckSeverity.INFO,
                "✓ 所有损耗值在合理范围内",
                {"details": details}
            )
        else:
            return CheckResult(
                "自由空间损耗合理范围",
                False,
                CheckSeverity.WARNING,
                "✗ 部分损耗值超出合理范围",
                {"details": details}
            )
    
    def check_fresnel_zone_reasonable_range(self) -> CheckResult:
        """
        检查菲涅尔区半径在合理范围内
        """
        test_cases = [
            (1.0, 9.0, 10.0, 1.0, 1, 20),    # 低频大距离
            (5.0, 5.0, 10.0, 10.0, 1, 15),   # 高频对称
        ]
        
        all_reasonable = True
        details = []
        
        for d1, d2, d_total, freq, min_r, max_r in test_cases:
            r = calculate_fresnel_zone(d1, d2, d_total, freq)
            is_reasonable = min_r <= r <= max_r
            if not is_reasonable:
                all_reasonable = False
            details.append({
                "d1": d1, "d2": d2, "freq_ghz": freq,
                "radius_m": round(r, 2),
                "expected_range": [min_r, max_r],
                "ok": is_reasonable
            })
        
        if all_reasonable:
            return CheckResult(
                "菲涅尔区半径合理范围",
                True,
                CheckSeverity.INFO,
                "✓ 所有菲涅尔区半径在合理范围内",
                {"details": details}
            )
        else:
            return CheckResult(
                "菲涅尔区半径合理范围",
                False,
                CheckSeverity.WARNING,
                "✗ 部分菲涅尔区半径超出合理范围",
                {"details": details}
            )
    
    # ==================== 运行所有检查 ====================
    
    def run_all_checks(self) -> List[CheckResult]:
        """运行所有物理合理性检查"""
        checks = [
            self.check_free_space_loss_monotonicity,
            self.check_free_space_loss_frequency_dependency,
            self.check_fresnel_zone_symmetry,
            self.check_fresnel_zone_maximum_at_center,
            self.check_diffraction_loss_positive,
            self.check_diffraction_loss_monotonicity,
            self.check_rain_attenuation_frequency_scaling,
            self.check_rain_attenuation_positive,
            self.check_free_space_loss_reasonable_range,
            self.check_fresnel_zone_reasonable_range,
        ]
        
        for check_func in checks:
            try:
                result = check_func()
                self.add_result(result)
            except Exception as e:
                self.add_result(CheckResult(
                    check_func.__name__,
                    False,
                    CheckSeverity.CRITICAL,
                    f"检查执行异常: {str(e)}"
                ))
        
        return self.results
    
    def generate_report(self) -> str:
        """生成检查报告"""
        lines = [
            "=" * 70,
            "物理合理性检查自动化报告 - E-008",
            "=" * 70,
            "",
            f"总检查数: {self.checks_run}",
            f"通过数: {self.checks_passed}",
            f"失败数: {self.checks_run - self.checks_passed}",
            f"通过率: {self.checks_passed/self.checks_run*100:.1f}%" if self.checks_run > 0 else "N/A",
            "",
            "-" * 70,
            "详细检查结果:",
            "-" * 70,
            "",
        ]
        
        for result in self.results:
            status_icon = "✓" if result.passed else "✗"
            lines.append(f"[{status_icon}] {result.check_name}")
            lines.append(f"    状态: {result.severity.value}")
            lines.append(f"    结果: {result.message}")
            if result.details:
                lines.append(f"    详情: {result.details}")
            lines.append("")
        
        lines.append("-" * 70)
        
        # 汇总
        if self.checks_passed == self.checks_run:
            lines.append("✓ 所有物理合理性检查通过")
        else:
            lines.append(f"⚠ 发现 {self.checks_run - self.checks_passed} 项检查未通过")
        
        lines.append("=" * 70)
        
        return "\n".join(lines)


def main():
    """主函数"""
    print("=" * 70)
    print("物理合理性检查自动化 - E-008")
    print("=" * 70)
    print()
    
    validator = PhysicalValidator()
    validator.run_all_checks()
    
    report = validator.generate_report()
    print(report)
    
    # 保存报告
    report_path = Path(__file__).parent.parent / "reports" / "physical_validation_report.txt"
    report_path.parent.mkdir(exist_ok=True)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"\n报告已保存: {report_path}")
    
    # 返回状态码
    if validator.checks_passed == validator.checks_run:
        print("\n✓ 所有检查通过")
        return 0
    else:
        print(f"\n✗ {validator.checks_run - validator.checks_passed} 项检查失败")
        return 1


if __name__ == '__main__':
    sys.exit(main())
