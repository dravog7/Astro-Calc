
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from astro_engine import AstroEngine
from datetime import datetime, time
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut
from timezonefinder import TimezoneFinder
import pytz

st.set_page_config(page_title="Astro Nature", layout="wide")

@st.cache_resource
def get_tz_finder():
    return TimezoneFinder()

def get_timezone_offset(lat, lon, date_obj):
    try:
        tf = get_tz_finder()
        tz_name = tf.timezone_at(lat=lat, lng=lon)
        if not tz_name:
            return "+00:00"
        
        tz = pytz.timezone(tz_name)
        # Combine date with noon to avoid edge cases at midnight if not critical
        dt = datetime.combine(date_obj, time(12, 0))
        localized = tz.localize(dt)
        offset = localized.utcoffset()
        
        total_seconds = int(offset.total_seconds())
        sign = "+" if total_seconds >= 0 else "-"
        total_seconds = abs(total_seconds)
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{sign}{hours:02d}:{minutes:02d}"
    except Exception:
        return "+00:00"

def get_lat_lon(city_name):
    try:
        geolocator = Nominatim(user_agent="astro_nature_app")
        location = geolocator.geocode(city_name)
        if location:
            return location.latitude, location.longitude
        return None, None
    except Exception:
        return None, None

def main():
    st.title("Astrological Nature Profile")
    st.markdown("### Fuzzy Nature Ontology Model")

    # Initialize Engine
    @st.cache_resource
    def get_engine():
        return AstroEngine()
    
    try:
        engine = get_engine()
    except Exception as e:
        st.error(f"Failed to initialize engine: {e}")
        return

    # Sidebar Inputs
    st.sidebar.header("Birth Data")
    
    b_date = st.sidebar.date_input("Date of Birth", value=datetime(1990, 1, 1))
    b_time = st.sidebar.time_input("Time of Birth", value=time(12, 0))
    
    st.sidebar.subheader("Location")
    loc_mode = st.sidebar.radio("Input Method", ["Search City", "Manual Coordinates"])
    
    lat, lon = 40.7128, -74.0060 # Default NYC
    
    if loc_mode == "Search City":
        city = st.sidebar.text_input("City Name", "New York")
        if st.sidebar.button("Search Location"):
            s_lat, s_lon = get_lat_lon(city)
            if s_lat is not None:
                st.sidebar.success(f"Found: {city} ({s_lat:.2f}, {s_lon:.2f})")
                lat, lon = s_lat, s_lon
                st.session_state['lat_lon'] = (lat, lon)
            else:
                st.sidebar.error("City not found.")
        elif 'lat_lon' in st.session_state:
            lat, lon = st.session_state['lat_lon']
    else:
        lat = st.sidebar.number_input("Latitude", value=40.7128, format="%.4f")
        lon = st.sidebar.number_input("Longitude", value=-74.0060, format="%.4f")
    
    
    # Auto-detect timezone based on location and date
    auto_tz = "+00:00"
    if lat is not None and lon is not None:
        auto_tz = get_timezone_offset(lat, lon, b_date)

    tz = st.sidebar.text_input("Timezone (e.g. +05:30, -05:00)", value=auto_tz)

    # Top-level Navigation
    main_tab1, main_tab2 = st.tabs(["Natal Chart", "Transits"])

    # Natal Chart Tab Logic
    with main_tab1:
        if st.sidebar.button("Calculate Chart"):
            date_str = b_date.strftime("%Y/%m/%d")
            time_str = b_time.strftime("%H:%M")
            
            try:
                with st.spinner("Calculating..."):
                    chart = engine.calculate_chart(date_str, time_str, tz, lat, lon)
                    st.session_state['natal_chart'] = chart
                    st.session_state['natal_profile'] = engine.get_nature_profile(chart)
            except Exception as e:
                st.error(f"Error calculating chart: {e}")

        if 'natal_chart' in st.session_state:
            chart = st.session_state['natal_chart']
            profile = st.session_state['natal_profile']

            # Display Results
            col1, col2 = st.columns([1, 1])
            
            with col1:
                st.subheader("Nature Profile")
                
                # Radar Chart
                categories = list(profile.keys())
                values = list(profile.values())
                if categories:
                    categories.append(categories[0])
                    values.append(values[0])

                fig = go.Figure(data=go.Scatterpolar(
                    r=values,
                    theta=categories,
                    fill='toself'
                ))

                fig.update_layout(
                    polar=dict(
                        radialaxis=dict(
                            visible=True,
                            range=[0, 1.0]
                        )),
                    showlegend=False
                )
                
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                st.subheader("Dominant Natures")
                sorted_profile = sorted(profile.items(), key=lambda x: x[1], reverse=True)
                for nature, score in sorted_profile[:5]:
                    st.metric(label=nature, value=f"{score:.2f}")

            # Custom CSS
            st.markdown("""
            <style>
            .pebble {
                padding: 4px 8px;
                border-radius: 12px;
                margin-right: 5px;
                display: inline-block;
                font-size: 0.9em;
                font-weight: 500;
                cursor: help;
                margin-bottom: 4px;
            }
            .p-planet { background-color: #E3F2FD; color: #0D47A1; border: 1px solid #BBDEFB; }
            .p-sign { background-color: #F3E5F5; color: #4A148C; border: 1px solid #E1BEE7; }
            .p-house { background-color: #E8F5E9; color: #1B5E20; border: 1px solid #C8E6C9; }
            .p-nature { background-color: #FFF3E0; color: #E65100; border: 1px solid #FFE0B2; }
            .row-container {
                padding: 10px 0;
                border-bottom: 1px solid #eee;
            }
            </style>
            """, unsafe_allow_html=True)

            def render_pebble(text, type_cls, tooltip):
                return f'<span class="pebble {type_cls}" title="{tooltip}">{text}</span>'

            def render_interaction_table(data, show_narrative=False):
                if not data:
                    st.write("No data.")
                    return
                
                # Header
                st.markdown(f"**{len(data)} Interactions**")
                
                for row in data:
                    e1 = row['Entity1']
                    e2 = row['Entity2']
                    narrative = row.get('Narrative', '')
                    
                    # Colors
                    c1 = f"p-{e1['type'].lower()}"
                    c2 = f"p-{e2['type'].lower()}"
                    
                    html = "<div class='row-container'>"
                    
                    # Entity Row with optional Narrative
                    if show_narrative and narrative:
                        # Hybrid rendering for House-Sign mainly
                        # "When it comes to [House Pebble], you tend to be [Sign Adjectives]." is complex to tag-ify perfectly if keywords are inside text.
                        # But simple appending works:
                        # [House] [Sign]
                        # "Narrative Text"
                        html += f"{render_pebble(e1['name'], c1, e1['desc'])}"
                        html += " <span>+</span> "
                        html += f"{render_pebble(e2['name'], c2, e2['desc'])}"
                        html += f"<div style='margin-top:2px; font-style:italic; color:#555;'>{narrative}</div>"
                    else:
                        html += f"{render_pebble(e1['name'], c1, e1['desc'])}"
                        html += " <span>in</span> "
                        html += f"{render_pebble(e2['name'], c2, e2['desc'])}"
                        if narrative:
                             html += f"<div style='margin-top:2px; font-style:italic; color:#555;'>...{narrative}</div>"
                    
                    if 'Meta' in row:
                        html += f"<div style='margin-top:2px; font-size:0.8em; color:#888;'>{row['Meta']}</div>"

                    html += "<div style='margin-top:5px;'>"
                    
                    if 'Natures' in row:
                         for n in row['Natures']:
                             label = f"{n['name']} ({n['score']:.1f})"
                             html += render_pebble(label, "p-nature", n['desc'])
                    
                    html += "</div></div>"
                    st.markdown(html, unsafe_allow_html=True)

            # Detailed Breakdown - Split Tables
            st.markdown("---")
            st.subheader("Detailed Analysis")
            
            ps_data, ph_data, hs_data, asp_data = engine.analyze_interactions(chart)
            
            tab1, tab2, tab3, tab4 = st.tabs(["Function", "Domain", "Context", "Dynamics"])
            
            with tab1:
                render_interaction_table(ps_data, show_narrative=False)
            
            with tab2:
                render_interaction_table(ph_data, show_narrative=False)

            with tab3:
                render_interaction_table(hs_data, show_narrative=True)

            with tab4:
                 render_interaction_table(asp_data, show_narrative=True)
            
            st.markdown(f"**Ascendant**: {chart.ascendant:.2f}° ({chart.objects['Ascendant']['sign']})")
        else:
            st.info("Fill in your birth data in the sidebar and click 'Calculate Chart' to begin.")

    # Transits Tab Logic
    with main_tab2:
        if 'natal_chart' not in st.session_state:
            st.warning("Please calculate your Natal Chart first to see Transits.")
        else:
            st.header("Transit Analysis")
            st.markdown("Compare today's sky with your birth chart.")
            
            t_col1, t_col2 = st.columns([1, 2])
            
            with t_col1:
                st.subheader("Current Location")
                t_city = st.text_input("Current City", "New York", key="t_city")
                if st.button("Search Transit location"):
                    ts_lat, ts_lon = get_lat_lon(t_city)
                    if ts_lat is not None:
                        st.session_state['t_lat_lon'] = (ts_lat, ts_lon)
                    else:
                        st.error("City not found.")
                
                t_lat, t_lon = st.session_state.get('t_lat_lon', (lat, lon))
                st.write(f"Calculating for: {t_lat:.2f}, {t_lon:.2f}")

            with t_col2:
                # Transit Time Selection
                st.subheader("Transit Time")
                now = datetime.now()
                t_date = st.date_input("Transit Date", value=now.date(), key="t_date_sel")
                t_time = st.time_input("Transit Time", value=now.time(), key="t_time_sel")
                
                t_date_str = t_date.strftime("%Y/%m/%d")
                t_time_str = t_time.strftime("%H:%M")
                
                try:
                    # Get observer and chart for the selected transit time
                    t_obs = engine._get_observer_at(t_date_str, t_time_str, "+00:00", t_lat, t_lon)
                    t_chart = engine.calculate_chart_with_obs(t_obs)
                    
                    st.success(f"Sky Data fetched for {t_date.strftime('%B %d, %Y')} {t_time.strftime('%H:%M')} (UTC)")
                    
                    transits = engine.analyze_transits(st.session_state['natal_chart'], t_chart, t_obs)
                    t_profile = engine.get_nature_profile(t_chart)
                    
                    st.divider()
                    st.subheader("Current Energy")
                    st.markdown("Dominant natures in the sky right now:")
                    
                    # Display top 3 Transit Natures
                    sorted_t = sorted(t_profile.items(), key=lambda x: x[1], reverse=True)
                    t_cols = st.columns(3)
                    for i, (nature, score) in enumerate(sorted_t[:3]):
                        with t_cols[i]:
                            st.metric(nature, f"{score:.2f}")

                    st.divider()
                    # Display Transit Aspects
                    st.subheader("Natal vs. Transit Dynamics")
                    if transits:
                        for row in transits:
                            st.markdown(row['Narrative'])
                            st.caption(f"{row['MaturityLabel']} | Orb: {row['Orb']:.1f}°")
                            st.info(f"**Duration**: {row['StartStr']} to {row['EndStr']} (approx.)")
                            st.divider()
                    else:
                        st.info("No significant transit aspects found right now.")
                        
                except Exception as e:
                    st.error(f"Error fetching transit data: {e}")


if __name__ == "__main__":
    main()
