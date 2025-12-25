
from astro_engine import AstroEngine
import sys

def test_engine():
    print("Initializing Engine...")
    try:
        engine = AstroEngine()
        if not engine.natures:
            print("FAILED: Natures list is empty.")
            return False
        
        print(f"Loaded {len(engine.natures)} natures.")
        
        # Check description fetch
        desc = engine.get_description('natures', 'Agency')
        print(f"Agency Description: {desc}")
        if not desc:
            print("FAILED: No description found.")
            return False

        print("Calculating chart...")
        chart_data = engine.calculate_chart('1993/06/26', '21:00', '+05:30', 9.9312, 76.2673)
        
        print("Calculating Nature Profile...")
        profile = engine.get_nature_profile(chart_data)
        print(f"Top Nature: {max(profile, key=profile.get)} ({max(profile.values())})")
            
        print("Testing Split Interactions...")
        ps, ph, hs = engine.analyze_interactions(chart_data)
        
        print(f"Planet-Sign Rows: {len(ps)}")
        print(f"Planet-House Rows: {len(ph)}")
        print(f"House-Sign Rows: {len(hs)}")
        
        if len(ps) > 0:
            print("Sample Planet-Sign:", ps[0])
        
        print("SUCCESS: Engine implementation verified.")
        return True
        
    except Exception as e:
        print(f"FAILED with Exception: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_engine()
    sys.exit(0 if success else 1)
