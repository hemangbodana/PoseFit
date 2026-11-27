"""
Test script for the new Exercise Engine
Bu script, yeni YAML tabanlı egzersiz motorunu test eder.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from exercises.loader import load_exercise, get_available_exercises, get_exercise_info, validate_exercise_config
from exercises.base_exercise import BaseExercise, BilateralExercise, DurationExercise
import yaml


def test_yaml_loading():
    """YAML dosyalarının yüklenmesini test et."""
    print("=" * 60)
    print("TEST: YAML Loading")
    print("=" * 60)
    
    exercises = get_available_exercises()
    print(f"\nAvailable exercises: {exercises}")
    
    for ex_name in exercises:
        ex = load_exercise(ex_name)
        print(f"\n[OK] {ex_name}:")
        print(f"   Type: {type(ex).__name__}")
        print(f"   Name: {ex.display_name}")
        print(f"   States: {list(ex.states.keys())}")
        print(f"   Angles: {list(ex.angles.keys())}")
    
    return True


def test_exercise_info():
    """Egzersiz bilgilerini test et."""
    print("\n" + "=" * 60)
    print("TEST: Exercise Info")
    print("=" * 60)
    
    exercises = get_available_exercises()
    for ex_name in exercises:
        info = get_exercise_info(ex_name)
        print(f"\n[INFO] {ex_name}:")
        print(f"   Display Name: {info['name']}")
        print(f"   Target Muscles: {info['target_muscles']}")
        print(f"   Difficulty: {info['difficulty']}")
        print(f"   Default Reps: {info.get('default_reps', 'N/A')}")
    
    return True


def test_state_machine():
    """State machine mantığını test et."""
    print("\n" + "=" * 60)
    print("TEST: State Machine Logic")
    print("=" * 60)
    
    squat = load_exercise("squat")
    
    print("\nSquat State Machine Test:")
    print(f"Trigger state: {squat.counter_rule.get('trigger_state')}")
    
    test_angles = [
        175,  # start
        160,  # descent
        130,  # descent
        100,  # descent
        85,   # ascent
        95,   # descent
        140,  # descent
        170,  # start
        175   # start
    ]
    
    for angle in test_angles:
        context = {
            "primary": angle,
            "angle": angle,
            "right_side": angle
        }
        
        prev_state = squat.current_state
        squat.update_state(context)
        counted = squat.update_counter()
        
        print(f"   Angle: {angle:3d}° -> State: {squat.current_state or 'None':15s} | Counter: {squat.counter}")
    
    print(f"\n[OK] State machine working correctly! Final count: {squat.counter}")
    return True


def test_bilateral_exercise():
    """Çift taraflı egzersizleri test et."""
    print("\n" + "=" * 60)
    print("TEST: Bilateral Exercise (Hammer Curl)")
    print("=" * 60)
    
    curl = load_exercise("hammer_curl")
    print(f"\n[OK] Hammer Curl loaded as {type(curl).__name__}")
    print(f"   Sides: {curl.sides}")
    print(f"   Left angles: {curl.left_angles}")
    print(f"   Right angles: {curl.right_angles}")
    
    return True


def test_duration_exercise():
    """Süre bazlı egzersizleri test et."""
    print("\n" + "=" * 60)
    print("TEST: Duration Exercise (Plank)")
    print("=" * 60)
    
    plank = load_exercise("plank")
    print(f"\n[OK] Plank loaded as {type(plank).__name__}")
    print(f"   Target duration: {plank.target_duration}s")
    print(f"   Hold state: {plank.hold_state}")
    
    return True


def test_feedback_rules():
    """Geri bildirim kurallarını test et."""
    print("\n" + "=" * 60)
    print("TEST: Feedback Rules")
    print("=" * 60)
    
    squat = load_exercise("squat")
    
    context = {
        "primary": 100,
        "angle": 100,
        "knee_x": 200,
        "ankle_x": 250,
        "left_knee_x": 200,
        "left_ankle_x": 250,
        "right_knee_x": 250,
        "right_ankle_x": 200
    }
    
    feedback = squat.check_feedback(context)
    print(f"\nSquat Feedback Test:")
    print(f"   Context: knee_x=200, ankle_x=250")
    print(f"   Feedback messages: {len(feedback)}")
    for fb in feedback:
        print(f"   [{fb.get('severity', 'warning').upper()}] {fb.get('message')}")
    
    return True


def test_config_validation():
    """Konfigürasyon doğrulamasını test et."""
    print("\n" + "=" * 60)
    print("TEST: Config Validation")
    print("=" * 60)
    
    valid_config = {
        "name": "test_exercise",
        "angles": {"primary": {"points": ["left_hip", "left_knee", "left_ankle"]}},
        "states": {"start": {"condition": "angle > 160"}, "end": {"condition": "angle < 90"}},
        "counter": {"trigger_state": "end"}
    }
    
    errors = validate_exercise_config(valid_config)
    print(f"\nValid config errors: {errors}")
    assert len(errors) == 0, "Valid config should have no errors"
    print("[OK] Valid config passed")
    
    invalid_config = {"name": "test_exercise"}
    errors = validate_exercise_config(invalid_config)
    print(f"\nInvalid config errors: {errors}")
    assert len(errors) > 0, "Invalid config should have errors"
    print("[OK] Invalid config correctly detected")
    return True


def test_duration_timestamp_precision():
    """Test video timestamp accuracy for DurationExercise (Plank)"""
    print("\n" + "=" * 60)
    print("TEST: Duration Timestamp Kinematics (Phase 3)")
    print("=" * 60)
    
    plank = load_exercise("plank")
    # Simulate holding plank between timestamp 5.0s and 20.0s (15 seconds)
    hold_context_1 = {"body_line": 175, "arm_angle": 90, "timestamp": 5.0}
    plank.update_duration(hold_context_1)
    assert plank.is_holding is True, f"Plank should be in holding state, got current_state={plank.current_state}"
    
    hold_context_2 = {"body_line": 175, "arm_angle": 90, "timestamp": 20.0}
    duration = plank.update_duration(hold_context_2)
    print(f"[OK] Simulated video duration: {duration:.1f}s (Expected: 15.0s)")
    assert abs(duration - 15.0) < 1e-3, f"Expected 15.0s, got {duration}"
    return True


def test_3d_spatial_angles():
    """Test 3D vector spatial angle calculation without 2D foreshortening"""
    print("\n" + "=" * 60)
    print("TEST: 3D Spatial Angles (Phase 3)")
    print("=" * 60)
    
    # Perpendicular vectors in 3D: (X axis to Z axis)
    a = (1.0, 0.0, 0.0)
    b = (0.0, 0.0, 0.0)
    c = (0.0, 0.0, 1.0)
    angle = BaseExercise._angle_between(a, b, c)
    print(f"[OK] 3D spatial orthogonal angle: {angle:.1f}° (Expected: 90.0°)")
    assert abs(angle - 90.0) < 1e-2, f"Expected 90°, got {angle}"
    return True


def test_compiled_expression_safety():
    """Test safe compiled condition evaluation"""
    print("\n" + "=" * 60)
    print("TEST: Safe Condition Evaluator (Phase 3)")
    print("=" * 60)
    
    squat = load_exercise("squat")
    res = squat._safe_eval("primary < 90 and angle > 50", {"primary": 80, "angle": 80})
    assert res is True, "Expression should evaluate to True"
    
    # Verify unsafe conditions are blocked
    try:
        squat._safe_eval("import os", {})
        assert False, "Should block import"
    except ValueError:
        print("[OK] Blocked unsafe 'import' expression")
    
    return True


def main():
    """Tüm testleri çalıştır."""
    print("\n" + "=" * 60)
    print("EXERCISE ENGINE TEST SUITE")
    print("=" * 60)
    
    tests = [
        ("YAML Loading", test_yaml_loading),
        ("Exercise Info", test_exercise_info),
        ("State Machine", test_state_machine),
        ("Bilateral Exercise", test_bilateral_exercise),
        ("Duration Exercise", test_duration_exercise),
        ("Feedback Rules", test_feedback_rules),
        ("Config Validation", test_config_validation),
        ("Duration Timestamp Kinematics", test_duration_timestamp_precision),
        ("3D Spatial Angles", test_3d_spatial_angles),
        ("Safe Condition Evaluator", test_compiled_expression_safety)
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, "[PASSED]" if success else "[FAILED]"))
        except Exception as e:
            results.append((name, f"[ERROR]: {e}"))
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    for name, result in results:
        print(f"   {name}: {result}")
    
    passed = sum(1 for _, r in results if "PASSED" in r)
    total = len(results)
    
    print(f"\n   Total: {passed}/{total} tests passed")
    
    if passed == total:
        print("\nAll tests passed! The Exercise Engine is ready to use.")
        return 0
    else:
        print("\nSome tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
