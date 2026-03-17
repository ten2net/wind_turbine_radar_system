"""
ITU-R标准验证测试 - E-003
验证电磁传播模型与ITU-R推荐标准的一致性
"""
import pytest
import math
import sys
from pathlib import Path

# 添加src到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from engine.calculations import (
    calculate_free_space_loss,
    calculate_fresnel_zone,
    calculate_diffraction_loss,
    calculate_rain_attenuation
)


class TestITURStandards:
    """ITU-R标准验证测试类"""
    
    def test_itu_r_p_525_free_space_loss(self):
        """
        验证自由空间损耗计算符合ITU-R P.525建议
        公式: Lfs = 32.45 + 20*log10(f) + 20*log10(d)
        f单位为MHz, d单位为km
        """
        test_cases = [
            # (frequency_mhz, distance_km, expected_db_tolerance)
            (100, 1, 52.45),      # 100MHz, 1km
            (1000, 10, 92.45),    # 1GHz, 10km
            (3000, 50, 115.97),   # 3GHz, 50km
            (10000, 100, 132.45), # 10GHz, 100km
        ]
        
        for freq_mhz, dist_km, expected_db in test_cases:
            result = calculate_free_space_loss(freq_mhz, dist_km)
            tolerance = 0.1  # 0.1dB容差
            assert abs(result - expected_db) < tolerance, \
                f"自由空间损耗验证失败: f={freq_mhz}MHz, d={dist_km}km, " \
                f"期望={expected_db}dB, 实际={result}dB"
    
    def test_itu_r_p_526_diffraction_loss(self):
        """
        验证绕射损耗计算符合ITU-R P.526建议
        测试刃形绕射模型
        """
        test_cases = [
            # (v_parameter, expected_loss_range_db)
            (-2.0, (15, 25)),    # 严重遮蔽
            (-1.0, (10, 20)),    # 中度遮蔽
            (0.0, (5, 8)),       # 边界
            (0.5, (8, 12)),      # 过渡区
            (1.0, (12, 16)),     # 轻微遮蔽
            (2.0, (16, 20)),     # 轻微影响
        ]
        
        for v_param, (min_loss, max_loss) in test_cases:
            result = calculate_diffraction_loss(v_param)
            assert min_loss <= result <= max_loss, \
                f"绕射损耗验证失败: v={v_param}, " \
                f"期望范围=[{min_loss}, {max_loss}]dB, 实际={result}dB"
    
    def test_itu_r_p_530_fresnel_zone(self):
        """
        验证菲涅尔区计算符合ITU-R P.530建议
        第一菲涅尔区半径: r1 = 17.32 * sqrt(d1*d2/(f*d))
        d1,d2单位为km, f单位为GHz, r1单位为米
        """
        test_cases = [
            # (d1_km, d2_km, total_d_km, freq_ghz, expected_radius_m)
            (0.5, 0.5, 1.0, 1.0, 8.66),    # 对称情况
            (0.3, 0.7, 1.0, 2.0, 4.47),    # 非对称
            (1.0, 4.0, 5.0, 5.0, 6.93),    # 长距离
            (2.0, 8.0, 10.0, 10.0, 6.93),  # 高频
        ]
        
        for d1, d2, d_total, freq_ghz, expected_r1 in test_cases:
            result = calculate_fresnel_zone(d1, d2, d_total, freq_ghz)
            tolerance = 0.5  # 0.5米容差
            assert abs(result - expected_r1) < tolerance, \
                f"菲涅尔区验证失败: d1={d1}km, d2={d2}km, f={freq_ghz}GHz, " \
                f"期望={expected_r1}m, 实际={result}m"
    
    def test_frequency_range_validity(self):
        """
        验证计算在标准频率范围内的有效性
        ITU-R标准适用频率范围: 100MHz - 100GHz
        """
        frequencies = [100, 500, 1000, 3000, 5000, 10000, 30000, 100000]  # MHz
        distance = 10  # km
        
        for freq in frequencies:
            loss = calculate_free_space_loss(freq, distance)
            # 验证损耗在合理范围 (40dB - 150dB)
            assert 40 <= loss <= 150, \
                f"频率 {freq}MHz 的损耗 {loss}dB 超出合理范围"
    
    def test_distance_range_validity(self):
        """
        验证计算在不同距离范围内的有效性
        测试从1km到1000km的范围
        """
        distances = [1, 5, 10, 50, 100, 500, 1000]  # km
        frequency = 1000  # MHz
        
        for dist in distances:
            loss = calculate_free_space_loss(frequency, dist)
            # 验证损耗单调递增
            if dist > 1:
                prev_loss = calculate_free_space_loss(frequency, dist / 2 if dist > 2 else 1)
                assert loss > prev_loss, \
                    f"距离 {dist}km 的损耗 {loss}dB 不大于前一点的 {prev_loss}dB"
    
    def test_rain_attenuation_itu_r_p_838(self):
        """
        验证雨衰计算符合ITU-R P.838建议
        测试典型频率和降雨率组合
        """
        test_cases = [
            # (frequency_ghz, rain_rate_mm_h, expected_range_db_km)
            (10, 25, (0.5, 1.5)),    # 10GHz, 大雨
            (20, 50, (2.0, 5.0)),    # 20GHz, 暴雨
            (30, 100, (5.0, 12.0)),  # 30GHz, 特大暴雨
        ]
        
        for freq_ghz, rain_rate, (min_att, max_att) in test_cases:
            result = calculate_rain_attenuation(freq_ghz, rain_rate, 1.0)  # 1km路径
            att_per_km = result  # dB/km
            assert min_att <= att_per_km <= max_att, \
                f"雨衰验证失败: f={freq_ghz}GHz, R={rain_rate}mm/h, " \
                f"期望范围=[{min_att}, {max_att}]dB/km, 实际={att_per_km}dB/km"


class TestAlgorithmAccuracy:
    """算法精度验证测试"""
    
    def test_free_space_loss_accuracy(self):
        """
        验证自由空间损耗计算精度
        与理论值对比，误差应小于0.01dB
        """
        frequency = 2400  # MHz (2.4GHz)
        distance = 10     # km
        
        # 理论计算
        expected = 32.45 + 20 * math.log10(frequency) + 20 * math.log10(distance)
        result = calculate_free_space_loss(frequency, distance)
        
        assert abs(result - expected) < 0.01, \
            f"自由空间损耗精度验证失败: 期望={expected:.6f}dB, 实际={result:.6f}dB, " \
            f"误差={abs(result - expected):.6f}dB"
    
    def test_fresnel_zone_symmetry(self):
        """
        验证菲涅尔区计算的对称性
        d1和d2互换应得到相同结果
        """
        d1, d2 = 3.0, 7.0
        d_total = 10.0
        freq_ghz = 5.0
        
        r1 = calculate_fresnel_zone(d1, d2, d_total, freq_ghz)
        r2 = calculate_fresnel_zone(d2, d1, d_total, freq_ghz)
        
        assert abs(r1 - r2) < 0.001, \
            f"菲涅尔区对称性验证失败: r1={r1}, r2={r2}"
    
    def test_diffraction_continuity(self):
        """
        验证绕射损耗计算的连续性
        v参数连续变化时，损耗应平滑过渡
        """
        v_values = [-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0]
        losses = [calculate_diffraction_loss(v) for v in v_values]
        
        # 验证单调递增
        for i in range(1, len(losses)):
            # 允许小的非单调变化，但总体趋势应递增
            if losses[i] < losses[i-1] - 0.5:  # 允许0.5dB的回退
                pytest.fail(f"绕射损耗非单调: v={v_values[i-1]}->{v_values[i]}, " 
                          f"loss={losses[i-1]}->{losses[i]}")


class TestStandardCompliance:
    """标准符合性测试"""
    
    def test_military_frequency_bands(self):
        """
        验证在军用频段计算的符合性
        L, S, C, X, Ku, K, Ka波段
        """
        military_bands = {
            'L': (1000, 2000),      # 1-2 GHz
            'S': (2000, 4000),      # 2-4 GHz
            'C': (4000, 8000),      # 4-8 GHz
            'X': (8000, 12000),     # 8-12 GHz
            'Ku': (12000, 18000),   # 12-18 GHz
            'K': (18000, 27000),    # 18-27 GHz
            'Ka': (27000, 40000),   # 27-40 GHz
        }
        
        distance = 50  # km
        
        for band, (f_min, f_max) in military_bands.items():
            freq_mhz = (f_min + f_max) / 2  # 取中频
            loss = calculate_free_space_loss(freq_mhz, distance)
            
            # 验证损耗在合理范围
            assert loss > 0, f"{band}波段损耗计算错误: {loss}dB"
            
            # 验证高频损耗大于低频
            if band != 'L':
                prev_freq = (military_bands['L'][0] + military_bands['L'][1]) / 2
                prev_loss = calculate_free_space_loss(prev_freq, distance)
                assert loss > prev_loss, \
                    f"{band}波段损耗({loss}dB)不大于L波段({prev_loss}dB)"
    
    def test_propagation_model_validity(self):
        """
        验证传播模型在典型场景下的有效性
        """
        scenarios = [
            {'name': '短距视距', 'freq': 3000, 'dist': 5, 'expected_range': (40, 70)},
            {'name': '中距视距', 'freq': 3000, 'dist': 50, 'expected_range': (80, 110)},
            {'name': '长距视距', 'freq': 3000, 'dist': 200, 'expected_range': (100, 130)},
            {'name': '高频短距', 'freq': 30000, 'dist': 10, 'expected_range': (80, 110)},
            {'name': '低频长距', 'freq': 300, 'dist': 500, 'expected_range': (70, 100)},
        ]
        
        for scenario in scenarios:
            loss = calculate_free_space_loss(
                scenario['freq'], 
                scenario['dist']
            )
            min_loss, max_loss = scenario['expected_range']
            assert min_loss <= loss <= max_loss, \
                f"场景'{scenario['name']}'验证失败: " \
                f"期望范围=[{min_loss}, {max_loss}]dB, 实际={loss}dB"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
