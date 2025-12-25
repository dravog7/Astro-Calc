
import math
import ephem
import yaml
from pathlib import Path
from datetime import datetime

# Load mappings
MAPPINGS_PATH = Path('mappings.yaml')

class ChartData:
    def __init__(self, objects, houses, ascendant):
        self.objects = objects  # {'Sun': {'lon': deg, 'sign': 'Aries', ...}, ...}
        self.houses = houses    # {1: deg, 2: deg, ...}
        self.ascendant = ascendant # deg

    def get_house_for_lon(self, lon):
        asc = self.ascendant
        diff = (lon - asc) % 360
        house_num = int(diff // 30) + 1
        return house_num

class AstroEngine:
    def __init__(self):
        self.config = self._load_try_yaml()
        self.natures_config = self.config.get('natures', {})
        self.planet_config = self.config.get('planets', {})
        self.sign_config = self.config.get('signs', {})
        self.house_config = self.config.get('houses', {})
        
        # Helper to get nature list
        self.natures = list(self.natures_config.keys())
        self.resonances = self.config.get('nature_resonances', {})

        # Mappings for ephem bodies
        self.body_map = {
            'Sun': ephem.Sun(),
            'Moon': ephem.Moon(),
            'Mercury': ephem.Mercury(),
            'Venus': ephem.Venus(),
            'Mars': ephem.Mars(),
            'Jupiter': ephem.Jupiter(),
            'Saturn': ephem.Saturn(),
            'Uranus': ephem.Uranus(),
            'Neptune': ephem.Neptune(),
            'Pluto': ephem.Pluto()
        }
        
        self.zodiac_signs = [
            'Aries', 'Taurus', 'Gemini', 'Cancer', 
            'Leo', 'Virgo', 'Libra', 'Scorpio', 
            'Sagittarius', 'Capricorn', 'Aquarius', 'Pisces'
        ]

    def _load_try_yaml(self):
        if not MAPPINGS_PATH.exists():
            return {}
        with open(MAPPINGS_PATH, 'r') as f:
            return yaml.safe_load(f)

    def _get_zodiac_sign(self, lon):
        idx = int(lon // 30) % 12
        return self.zodiac_signs[idx]
        
    def _calculate_ascendant(self, obs):
        eps = 23.4392911 * math.pi / 180.0
        ra_mc = obs.sidereal_time()
        num = math.cos(ra_mc)
        den = - (math.sin(eps) * math.tan(obs.lat) + math.cos(eps) * math.sin(ra_mc))
        asc_rad = math.atan2(num, den)
        asc_deg = math.degrees(asc_rad)
        return asc_deg % 360

    def _get_observer_at(self, date_str, time_str, tz_str, lat, lon):
        obs = ephem.Observer()
        obs.lat = str(lat)
        obs.lon = str(lon)
        
        dt_local = datetime.strptime(f"{date_str} {time_str}", "%Y/%m/%d %H:%M")
        sign = 1 if tz_str.startswith('+') else -1
        parts = tz_str.replace('+','').replace('-','').split(':')
        offset_hours = float(parts[0]) + float(parts[1])/60.0
        
        import datetime as dt_mod
        utc_dt = dt_local - dt_mod.timedelta(hours=sign * offset_hours)
        obs.date = utc_dt
        return obs

    def calculate_chart(self, date_str, time_str, tz_str, lat, lon):
        obs = ephem.Observer()
        obs.lat = str(lat)
        obs.lon = str(lon)
        
        dt_local = datetime.strptime(f"{date_str} {time_str}", "%Y/%m/%d %H:%M")
        sign = 1 if tz_str.startswith('+') else -1
        parts = tz_str.replace('+','').replace('-','').split(':')
        offset_hours = float(parts[0]) + float(parts[1])/60.0
        
        import datetime as dt_mod
        utc_dt = dt_local - dt_mod.timedelta(hours=sign * offset_hours)
        obs.date = utc_dt
        
        objects_data = {}
        for name, body in self.body_map.items():
            body.compute(obs)
            ecl = ephem.Ecliptic(body)
            lon_deg = math.degrees(ecl.lon)
            sign = self._get_zodiac_sign(lon_deg)
            objects_data[name] = {
                'id': name,
                'lon': lon_deg,
                'sign': sign
            }
            
        asc_deg = self._calculate_ascendant(obs)
        objects_data['Ascendant'] = {
            'id': 'Ascendant',
            'lon': asc_deg,
            'sign': self._get_zodiac_sign(asc_deg)
        }
        
        houses = {}
        for i in range(1, 13):
            cusp = (asc_deg + (i-1)*30) % 360
            houses[i] = cusp
            
        return ChartData(objects_data, houses, asc_deg)

    def calculate_chart_with_obs(self, obs):
        """Helper to compute chart from an existing observer object."""
        objects_data = {}
        for name, body in self.body_map.items():
            body.compute(obs)
            ecl = ephem.Ecliptic(body)
            lon_deg = math.degrees(ecl.lon)
            sign = self._get_zodiac_sign(lon_deg)
            objects_data[name] = {
                'id': name,
                'lon': lon_deg,
                'sign': sign
            }
            
        asc_deg = self._calculate_ascendant(obs)
        objects_data['Ascendant'] = {
            'id': 'Ascendant',
            'lon': asc_deg,
            'sign': self._get_zodiac_sign(asc_deg)
        }
        
        houses = {}
        for i in range(1, 13):
            cusp = (asc_deg + (i-1)*30) % 360
            houses[i] = cusp
            
        return ChartData(objects_data, houses, asc_deg)

    # --- Maturity & Progression Helpers ---

    def _calculate_maturity_factor(self, value, max_val):
        """
        Calculates a 'Triangle' factor peaking at the center.
        0 -> 0.0
        max_val/2 -> 1.0
        max_val -> 0.0
        """
        center = max_val / 2.0
        if center == 0: return 0.0
        factor = 1.0 - abs(value - center) / center
        return max(0.0, factor)

    def _get_progress_label(self, progress, max_val):
        """Returns a string label for the progress."""
        ratio = progress / max_val
        if ratio < 0.33: return "Emerging"
        if ratio < 0.66: return "Establishing"
        return "Mature"

    def _calculate_aspects(self, chart_data):
        aspects_config = self.config.get('aspects', {})
        results = []
        
        # Define bodies to check (exclude Ascendant for now if treating only planets)
        bodies = [k for k in chart_data.objects.keys() if k != 'Ascendant']
        
        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                p1_name = bodies[i]
                p2_name = bodies[j]
                
                l1 = chart_data.objects[p1_name]['lon']
                l2 = chart_data.objects[p2_name]['lon']
                
                diff = abs(l1 - l2)
                diff = diff if diff <= 180 else 360 - diff
                
                for asp_name, asp_def in aspects_config.items():
                    angle = asp_def['angle']
                    orb_limit = asp_def['orb']
                    verb = asp_def.get('verb', 'interacts with')
                    
                    orb = abs(diff - angle)
                    if orb <= orb_limit:
                        # Found aspect
                        maturity_score = orb / orb_limit
                        maturity_label = "Mature" if maturity_score > 0.5 else "Exact/Intense"
                        
                        r1 = self.get_text_field('planets', p1_name, 'role_narrative')
                        r2 = self.get_text_field('planets', p2_name, 'role_narrative')
                        
                        # Clean up r2 for better flow (e.g. "Your emotions" -> "your emotions")
                        r2_clean = r2.lower() if r2 else p2_name
                        
                        full_narrative = f"{r1} **{verb}** {r2_clean}." if r1 else f"**{p1_name} {verb} {p2_name}**."
                        
                        results.append({
                            "Entity1": {'type': 'Planet', 'name': p1_name, 'desc': self.get_description('planets', p1_name)},
                            "Entity2": {'type': 'Planet', 'name': p2_name, 'desc': self.get_description('planets', p2_name)},
                            "Aspect": asp_name,
                            "Orb": orb,
                            "MaturityScore": maturity_score,
                            "MaturityLabel": maturity_label,
                            "Narrative": f"{full_narrative} ({maturity_label}, Orb {orb:.1f}°)"
                        })
        return results

    # --- New Logic for Structure with 'weights' ---

    def _get_weights(self, category, key):
        """Helper to safely fetch weights dictionary from config."""
        if category == 'planets':
            return self.planet_config.get(key, {}).get('weights', {})
        elif category == 'signs':
            return self.sign_config.get(key, {}).get('weights', {})
        elif category == 'houses':
            return self.house_config.get(key, {}).get('weights', {})
        return {}

    def _calculate_resonance_interaction(self, p_weights, s_weights):
        """
        Calculates modified nature scores based on cross-nature resonances.
        Total(T) = P(T) + S(T) + sum_j [ P(T) * S(j) * Res(T, j) ] + sum_i [ P(i) * S(T) * Res(i, T) ]
        """
        final = {n: (p_weights.get(n, 0.0) + s_weights.get(n, 0.0)) for n in self.natures}
        
        for t_nature in self.natures:
            p_val = p_weights.get(t_nature, 0.0)
            s_val = s_weights.get(t_nature, 0.0)
            
            # 1. Effect of Sign-Natures on Planet-Nature T
            if p_val > 0:
                for s_nature, s_score in s_weights.items():
                    res = self.resonances.get(t_nature, {}).get(s_nature, 0.0)
                    if res != 0:
                        final[t_nature] += p_val * s_score * res
            
            # 2. Effect of Planet-Natures on Sign-Nature T (if planet has no T, it still acts on sign's T)
            if s_val > 0:
                for p_nature, p_score in p_weights.items():
                    if p_nature == t_nature: continue # Already handled in synergy if p_val > 0
                    res = self.resonances.get(p_nature, {}).get(t_nature, 0.0)
                    if res != 0:
                        final[t_nature] += p_score * s_val * res
                        
        return final

    def get_description(self, category, key):
        """Fetch description for UI."""
        if category == 'natures':
            return self.natures_config.get(key, {}).get('description', '')
        elif category == 'planets':
            return self.planet_config.get(key, {}).get('description', '')
        elif category == 'signs':
            return self.sign_config.get(key, {}).get('description', '')
        elif category == 'houses':
            return self.house_config.get(key, {}).get('description', '')
        return ""

    def get_nature_profile(self, chart_data):
        scores = {n: 0.0 for n in self.natures}

        for name, data in chart_data.objects.items():
            # Include Ascendant as significant
            planet_id = name
            sign_id = data['sign']
            house_num = chart_data.get_house_for_lon(data['lon'])
            house_id = f"House{house_num}"

            p_weights = self._get_weights('planets', planet_id)
            s_weights = self._get_weights('signs', sign_id)
            h_weights = self._get_weights('houses', house_id)

            # If using Ascendant as a Planet-like entity, 
            # we need to ensure 'Ascendant' key exists in planet_config or skipped.
            # Start simpl: Skip if not configured.
            # But user said: "Strongly from... Ascendant". 
            # I must ensure Ascendant has weights relative to Identity if defined, or just use Sign/House.
            # My YAML file didn't define "Ascendant" under planets.
            # Ideally, I should treat Ascendant's SIGN nicely.
            # For now, let's gracefully handle missing planet weights (Ascendant has none).
            
            # Progression: Planet in Sign
            deg_in_sign = data['lon'] % 30
            s_factor = self._calculate_maturity_factor(deg_in_sign, 30.0)
            
            # Progression: Planet in House
            # Need house start/end.
            # Simplified: assume equal 30 deg houses for calculation if using Whole Sign 
            # OR (better) use data['lon'] relative to house cusp
            cusp = chart_data.houses[house_num]
            next_cusp = chart_data.houses[house_num + 1 if house_num < 12 else 1]
            if next_cusp < cusp: next_cusp += 360 # Wrap around
            p_lon_adj = data['lon']
            if p_lon_adj < cusp: p_lon_adj += 360
            
            house_span = next_cusp - cusp
            dist_in_house = p_lon_adj - cusp
            h_factor = self._calculate_maturity_factor(dist_in_house, house_span)

            # Resonance Interaction for Sign
            s_w_scaled = {k: v * s_factor for k, v in s_weights.items()}
            h_w_scaled = {k: v * h_factor for k, v in h_weights.items()}
            
            res_s = self._calculate_resonance_interaction(p_weights, s_w_scaled)
            res_h = self._calculate_resonance_interaction(p_weights, h_w_scaled)

            for nature in self.natures:
                scores[nature] += res_s.get(nature, 0.0)
                scores[nature] += res_h.get(nature, 0.0)
        
        max_val = max(scores.values()) if scores and max(scores.values()) > 0 else 1.0
        normalized = {k: round(v / max_val, 2) for k, v in scores.items()}
        return normalized

    def get_text_field(self, category, key, field):
        """Fetch custom text field (context/adjectives)."""
        if category == 'planets':
            return self.planet_config.get(key, {}).get(field, '')
        elif category == 'signs':
            return self.sign_config.get(key, {}).get(field, '')
        elif category == 'houses':
            return self.house_config.get(key, {}).get(field, '')
        return ""

    def analyze_interactions(self, chart_data):
        """
        Returns rich data for:
        1. Planet x Sign
        2. Planet x House
        3. House x Sign
        4. Planet x Planet (Aspects)
        """
        
        planet_sign_data = []
        planet_house_data = []
        house_sign_data = []
        
        # Calculate Aspects
        planet_aspect_data = self._calculate_aspects(chart_data)
        
        # Helper to format natures with scores
        def fmt_natures(weight_dicts):
            combined = {}
            for d in weight_dicts:
                for k, v in d.items():
                    combined[k] = combined.get(k, 0) + v
            # Return list of (Name, Score, Description)
            top = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:3]
            res = []
            for n, v in top:
                desc = self.get_description('natures', n)
                res.append({'name': n, 'score': round(v, 2), 'desc': desc})
            return res

        def scale_weights(weights, factor):
            return {k: v * factor for k, v in weights.items()}

        for name, data in chart_data.objects.items():
            if name == 'Ascendant': continue
            
            planet = name
            sign = data['sign']
            house_num = chart_data.get_house_for_lon(data['lon'])
            house = f"House{house_num}"

            # Progression Data for UI
            deg_in_sign = data['lon'] % 30
            
            # House Progression
            cusp = chart_data.houses[house_num]
            next_cusp = chart_data.houses[house_num + 1 if house_num < 12 else 1]
            if next_cusp < cusp: next_cusp += 360
            p_lon_adj = data['lon']
            if p_lon_adj < cusp: p_lon_adj += 360
            house_span = next_cusp - cusp
            dist_in_house = p_lon_adj - cusp
            pct_house = (dist_in_house / house_span) * 100
            
            p_w = self._get_weights('planets', planet)
            s_w = self._get_weights('signs', sign)
            h_w = self._get_weights('houses', house)
            
            # Application of maturity factors for total logic vs UI display:
            # The UI rows for "Function" and "Domain" should show scaled scores.
            s_factor = self._calculate_maturity_factor(deg_in_sign, 30.0)
            h_factor = self._calculate_maturity_factor(dist_in_house, house_span)
            
            s_w_scaled = scale_weights(s_w, s_factor)
            h_w_scaled = scale_weights(h_w, h_factor)
            
            # Resonance Interaction
            res_s = self._calculate_resonance_interaction(p_w, s_w_scaled)
            res_h = self._calculate_resonance_interaction(p_w, h_w_scaled)

            # 1. Planet-Sign
            s_adj = self.get_text_field('signs', sign, 'adjectives')
            p_role = self.get_text_field('planets', planet, 'role_narrative')
            
            p_narrative = ""
            if p_role and s_adj:
                 p_narrative = f"{p_role} **{s_adj}**."
            elif s_adj:
                 p_narrative = f"**{s_adj}**."
            
            ps_mat_label = self._get_progress_label(deg_in_sign, 30.0)
            ps_meta = f"{deg_in_sign:.1f}° ({ps_mat_label}, Factor: {s_factor:.2f})"

            planet_sign_data.append({
                "Entity1": {'type': 'Planet', 'name': planet, 'desc': self.get_description('planets', planet)},
                "Entity2": {'type': 'Sign', 'name': sign, 'desc': self.get_description('signs', sign)},
                "Natures": fmt_natures([res_s]), # Use the interaction result directly
                "Narrative": p_narrative,
                "Meta": ps_meta
            })
            
            # 2. Planet-House
            h_ctx = self.get_text_field('houses', house, 'context')
            
            h_narrative = ""
            if p_role and h_ctx:
                h_narrative = f"{p_role} focused on **{h_ctx}**."
            elif h_ctx:
                 h_narrative = f"Focused on **{h_ctx}**."

            ph_mat_label = self._get_progress_label(dist_in_house, house_span)
            ph_meta = f"{pct_house:.0f}% ({ph_mat_label}, Factor: {h_factor:.2f})"

            planet_house_data.append({
                "Entity1": {'type': 'Planet', 'name': planet, 'desc': self.get_description('planets', planet)},
                "Entity2": {'type': 'House', 'name': house, 'desc': self.get_description('houses', house)},
                "Natures": fmt_natures([res_h]), # Use the interaction result directly
                "Narrative": h_narrative,
                "Meta": ph_meta
            })

        # 3. House-Sign
        for h_num, deg in chart_data.houses.items():
            sign = self._get_zodiac_sign(deg)
            house = f"House{h_num}"
            
            h_w = self._get_weights('houses', house)
            s_w = self._get_weights('signs', sign)
            
            # For House-Sign, we use the degree of the house cusp
            s_factor = self._calculate_maturity_factor(deg % 30, 30.0)
            s_w_scaled = scale_weights(s_w, s_factor)
            
            # Interaction: No planet in House-Sign directly here, 
            # but maybe House-Sign interaction? 
            # I'll treat House as "Planet" source for this resonance to keep it consistent.
            res_hs = self._calculate_resonance_interaction(h_w, s_w_scaled)
            
            h_ctx = self.get_text_field('houses', house, 'context')
            s_adj = self.get_text_field('signs', sign, 'adjectives')
            
            # Narrative: "When it comes to [House Context], you tend to be [Sign Adjectives]."
            narrative = ""
            if h_ctx and s_adj:
                narrative = f"When it comes to **{h_ctx}**, you tend to be **{s_adj}**."
            
            house_sign_data.append({
                "Entity1": {'type': 'House', 'name': house, 'desc': self.get_description('houses', house)},
                "Entity2": {'type': 'Sign', 'name': sign, 'desc': self.get_description('signs', sign)},
                "Natures": fmt_natures([res_hs]),
                "Narrative": narrative,
                "Meta": f"{deg % 30:.1f}° (Factor: {s_factor:.2f})"
            })
            
        return planet_sign_data, planet_house_data, house_sign_data, planet_aspect_data

    def get_current_chart(self, lat, lon, date_str, time_str, tz_str="+00:00"):
        """Fetches planetary positions for a specific location and time (Transits)."""
        return self.calculate_chart(date_str, time_str, tz_str, lat, lon)

    def find_aspect_window(self, t_name, n_lon, target_obs, asp_def):
        """
        Searches backward and forward to find when the transit aspect enters and leaves the orb.
        """
        import datetime as dt_mod
        angle = asp_def['angle']
        orb_limit = asp_def['orb']
        body = self.body_map[t_name]
        
        def get_orb_at(obs):
            body.compute(obs)
            t_lon = math.degrees(ephem.Ecliptic(body).lon)
            diff = abs(t_lon - n_lon)
            diff = diff if diff <= 180 else 360 - diff
            return abs(diff - angle)

        # Determine step size and search limit based on planet speed
        if t_name == 'Moon':
            step = dt_mod.timedelta(hours=2)
            max_days = 7
        elif t_name in ['Sun', 'Mercury', 'Venus', 'Mars']:
            step = dt_mod.timedelta(days=1)
            max_days = 45
        elif t_name in ['Jupiter', 'Saturn']:
            step = dt_mod.timedelta(days=3)
            max_days = 365 * 2
        else: # Uranus, Neptune, Pluto
            step = dt_mod.timedelta(days=10) 
            max_days = 365 * 5 # Search up to 5 years

        # Search backward
        start_date = target_obs.date.datetime()
        final_start = start_date
        final_end = start_date
        hit_start_cap = False
        hit_end_cap = False
        
        curr_obs = ephem.Observer()
        curr_obs.lat, curr_obs.lon = target_obs.lat, target_obs.lon
        
        tmp_date = start_date
        while (start_date - tmp_date).days < max_days:
            tmp_date -= step
            curr_obs.date = tmp_date
            if get_orb_at(curr_obs) > orb_limit:
                break
            final_start = tmp_date
        else:
            hit_start_cap = True

        # Search forward
        tmp_date = start_date
        while (tmp_date - start_date).days < max_days:
            tmp_date += step
            curr_obs.date = tmp_date
            if get_orb_at(curr_obs) > orb_limit:
                break
            final_end = tmp_date
        else:
            hit_end_cap = True
            
        return final_start, final_end, hit_start_cap, hit_end_cap

    def analyze_transits(self, natal_chart, transit_chart, target_obs):
        """
        Interprets how Today's Sky (Transit) interacts with the Natal Chart.
        Returns aspects between Transit Planets and Natal Planets.
        """
        aspects_config = self.config.get('aspects', {})
        results = []
        
        natal_bodies = [k for k in natal_chart.objects.keys() if k != 'Ascendant']
        transit_bodies = [k for k in transit_chart.objects.keys() if k != 'Ascendant']
        
        for t_name in transit_bodies:
            t_lon = transit_chart.objects[t_name]['lon']
            
            for n_name in natal_bodies:
                n_lon = natal_chart.objects[n_name]['lon']
                
                diff = abs(t_lon - n_lon)
                diff = diff if diff <= 180 else 360 - diff
                
                for asp_name, asp_def in aspects_config.items():
                    angle = asp_def['angle']
                    orb_limit = asp_def['orb']
                    
                    orb = abs(diff - angle)
                    if orb <= orb_limit:
                        maturity_score = orb / orb_limit
                        maturity_label = "Mature" if maturity_score > 0.5 else "Exact/Intense"
                        
                        # Find timing
                        t_start, t_end, cap_s, cap_e = self.find_aspect_window(t_name, n_lon, target_obs, asp_def)
                        
                        start_str = t_start.strftime("%Y-%m-%d %H:%M") + (" (or earlier)" if cap_s else "")
                        end_str = t_end.strftime("%Y-%m-%d %H:%M") + (" (or later)" if cap_e else "")

                        # House Placement Calculation (Relative to Natal Chart)
                        t_house_num = natal_chart.get_house_for_lon(t_lon)
                        n_house_num = natal_chart.get_house_for_lon(n_lon)

                        def get_ordinal(n):
                            return f"{n}" + ("th" if 4 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))

                        # Synthesis Construction (Natal-Centric & Descriptive)
                        # e.g. "The core identity expressed through community involvement (11th house) 
                        # is effortlessly supported by the current focus on communication (3rd house)."
                        t_syn = self.get_text_field('planets', t_name, 'synthesis_transit') or t_name
                        n_syn = self.get_text_field('planets', n_name, 'synthesis_natal') or n_name
                        t_h_syn = self.get_text_field('houses', f"House{t_house_num}", 'synthesis') or f"the area of your {get_ordinal(t_house_num)} house"
                        n_h_syn = self.get_text_field('houses', f"House{n_house_num}", 'synthesis') or f"the area of your {get_ordinal(n_house_num)} house"
                        asp_syn_verb = asp_def.get('synthesis_verb', 'interacts with')
                        
                        t_ord = get_ordinal(t_house_num)
                        n_ord = get_ordinal(n_house_num)
                        
                        clean_synthesis = f"The {n_syn} expressed through {n_h_syn} ({n_ord} house) {asp_syn_verb} the {t_syn} on {t_h_syn} ({t_ord} house)."

                        # Building the breakdown lines
                        lines = [
                            f"**{n_name} (Natal, {n_ord})** {asp_name} **{t_name} (Transit, {t_ord})**",
                            f"*{clean_synthesis}*"
                        ]
                        full_narrative = "\n\n".join(lines).strip()
                        
                        results.append({
                            "Transit": t_name,
                            "Natal": n_name,
                            "Aspect": asp_name,
                            "Orb": orb,
                            "MaturityLabel": maturity_label,
                            "Narrative": full_narrative,
                            "StartStr": start_str,
                            "EndStr": end_str
                        })
        return results

    def _get_top_natures(self, weight_dicts):
        # Deprecated by new fmt_natures logic inside analyze_interactions
        return ""
