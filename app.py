import streamlit as st
import pandas as pd
import plotly.express as px  # Replaces matplotlib
from pytrends.request import TrendReq

# Init
st.set_page_config(layout='wide')
pytrends = TrendReq(hl='en-US', tz=360)

# --- Functions for Caching ---
# Caching the pytrends calls will prevent re-running the API request on every interaction.
@st.cache_data
def get_interest_over_time(keywords, timeframe, geo, category, gprop):
    pytrends.build_payload(keywords, cat=category, timeframe=timeframe, geo=geo, gprop=gprop)
    return pytrends.interest_over_time()

@st.cache_data
def get_related_queries(keyword, timeframe, geo, category, gprop):
    pytrends.build_payload([keyword], cat=category, timeframe=timeframe, geo=geo, gprop=gprop)
    return pytrends.related_queries()

@st.cache_data
def get_interest_by_region(keyword, timeframe, geo, category, gprop):
    pytrends.build_payload([keyword], cat=category, timeframe=timeframe, geo=geo, gprop=gprop)
    return pytrends.interest_by_region(resolution='COUNTRY', inc_low_vol=True, inc_geo_code=False)


# --- UI Inputs ---
st.title(':mag: Google Trends Explorer')
keywords_input = st.text_input('Enter keywords (comma-separated):', 'nike, adidas, reebok, under armour')
keywords = [kw.strip() for kw in keywords_input.split(',') if kw.strip()]
timeframes = ['today 5-y', 'today 12-m', 'today 3-m', 'today 1-m']
timeframe = st.selectbox('Select timeframe:', timeframes)
geo = st.text_input('Enter Geo code (e.g., US, IN) or leave blank for worldwide:', '')
category = '0'  # All
gprop = ''      # Web search

# Button to start
if st.button('Analyze Trends'):
    if not keywords:
        st.warning('Please enter at least one keyword.')
    else:
        # --- INTEREST OVER TIME (PLOTLY) ---
        trend_data = get_interest_over_time(keywords, timeframe, geo, category, gprop)
        
        if trend_data.empty:
            st.error('No data returned for this combination. Try a different geo or timeframe.')
        else:
            st.subheader(':chart_with_upwards_trend: Interest Over Time')
            # Create a Plotly figure
            fig = px.line(
                trend_data, 
                x=trend_data.index, 
                y=keywords,
                title='Search Interest Over Time',
                labels={'value': 'Relative Interest', 'index': 'Date', 'variable': 'Keyword'}
            )
            fig.update_layout(legend_title_text='Keywords')
            # Display the interactive chart
            st.plotly_chart(fig, use_container_width=True)
            
            # --- DOWNLOAD BUTTON ---
            csv_data = trend_data.to_csv().encode('utf-8')
            st.download_button(
                label=':inbox_tray: Download Trend Data as CSV',
                data=csv_data,
                file_name='interest_over_time.csv',
                mime='text/csv'
            )

        # === DASHBOARD PER KEYWORD (PLOTLY) ===
        st.subheader(':bar_chart: Per-Keyword Deep Dive')
        for keyword in keywords:
            with st.expander(f':mag_right: Analysis for "{keyword}"'):
                try:
                    # Use the main trend_data DataFrame and filter for the single keyword
                    # This avoids making a new API call for each keyword
                    if keyword in trend_data.columns:
                        data = trend_data[[keyword]].dropna()
                    else:
                        st.warning(f'Could not retrieve data for "{keyword}".')
                        continue

                    # --- Trend classification ---
                    five_year_avg = round(data[keyword].mean(), 2)
                    last_year_avg = round(data[keyword][-52:].mean(), 2) if len(data) >= 52 else round(data[keyword].mean(), 2)
                    change = round(((last_year_avg / five_year_avg) - 1) * 100, 2) if five_year_avg else 0.0

                    # (Classification logic remains the same)
                    status = 'Needs Review'
                    if five_year_avg > 75:
                        if abs(change) <= 5: status = 'Stable'
                        elif change > 5: status = 'Stable & Increasing'
                        else: status = 'Stable & Decreasing'
                    elif 60 < five_year_avg <= 75:
                        if abs(change) <= 15: status = 'Relatively Stable'
                        elif change > 15: status = 'Relatively Stable & Increasing'
                        else: status = 'Relatively Stable & Decreasing'
                    elif 20 < five_year_avg <= 60:
                        if abs(change) <= 15: status = 'Seasonal'
                        elif change > 15: status = 'Trending'
                        else: status = 'Significantly Decreasing'
                    elif 5 < five_year_avg <= 20:
                        if abs(change) <= 15: status = 'Cyclical'
                        elif change > 15: status = 'New & Trending'
                        else: status = 'Declining'
                    elif 0 < five_year_avg <= 5:
                        if change > 15: status = 'Very New & Spiking'
                        elif change < -15: status = 'Fading from Low Interest'
                        else: status = 'Minimal but Steady'
                    
                    # --- Create columns for layout ---
                    col_summary, col_chart = st.columns([1, 2])

                    with col_summary:
                        st.markdown('#### :abacus: Summary')
                        st.metric('5-Year Avg Interest', five_year_avg)
                        st.metric('Last Year Avg Interest', last_year_avg)
                        st.metric('Change (%)', change)
                        st.success(f'Classification: **{status}**')

                    with col_chart:
                        # --- Trend chart (PLOTLY) ---
                        fig2 = px.line(
                            data, 
                            x=data.index, 
                            y=keyword,
                            title=f'Interest for "{keyword}"'
                        )
                        st.plotly_chart(fig2, use_container_width=True)

                    # --- Regional interest & Related Queries ---
                    st.markdown("---")
                    col_region, col_related = st.columns(2)
                    
                    with col_region:
                        st.markdown('#### :earth_africa: Top Regions')
                        region_data = get_interest_by_region(keyword, 'today 5-y', geo, category, gprop)
                        if not region_data.empty and keyword in region_data.columns:
                            top_regions = region_data[[keyword]].sort_values(by=keyword, ascending=False).head(10)
                            st.bar_chart(top_regions, height=350)
                        else:
                            st.write("No regional data found.")

                    with col_related:
                        st.markdown('#### :link: Related Queries')
                        related = get_related_queries(keyword, 'today 5-y', geo, category, gprop)
                        top_df = related.get(keyword, {}).get('top')
                        if top_df is not None:
                            st.dataframe(top_df, height=350)
                        else:
                            st.write('No related queries found.')

                except Exception as e:
                    st.error(f"An error occurred for keyword '{keyword}': {e}")