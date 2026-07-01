from helpers import *
import streamlit as st
import folium
from streamlit_folium import folium_static

# Resource URLs
station_url = "https://guadalajara.publicbikesystem.net/customer/gbfs/v3.0/station_status.json"
latlon_url = "https://guadalajara.publicbikesystem.net/customer/gbfs/v3.0/station_information.json"

st.title("Estado de estaciones de MiBici")
st.markdown("Este panel monitorea la disponibilidad de bicicletas en cada estación del sistema de bicicletas compartidas de Guadalajara (MiBici).")

# Fetch data for initial display
data_df = query_station_status(station_url)
latlon_df = get_station_latlon(latlon_url)
data = join_latlon(data_df, latlon_df)
#st.dataframe(data)

col1, col2, col3 = st.columns(3)

with col1:
    st.metric(label = 'Bicis libres', value = sum(data['num_bikes_available']))
    st.metric(label = 'ASTRO bicis libres', value = sum(data['ASTRO']))

with col2:
    st.metric(label = 'Estaciones con bicis libres', value = len(data[data['num_bikes_available'] > 0]))
    st.metric(label = 'Estaciones con ASTRO bicis libres', value = len(data[data['ASTRO'] > 0]))

with col3:
    st.metric(label = 'Estaciones con \'docks\' vacíos', value = len(data[data['num_docks_available'] > 0]))

findmeabike = False
findmeadock = False

with st.sidebar:
    bike_method = st.selectbox(
        "¿Buscas tomar o dejar una bici?",
        ('Tomar', 'Dejar')
    )
    if bike_method == 'Tomar':
        input_bike_modes = st.multiselect(
            '¿Qué tipo de bici buscas?',
            ['FIT', 'ICONIC', 'ASTRO (E-bike)'],
        )
        st.header('¿Dónde andas?')
        input_street = st.text_input('Calle', "")
        input_city = st.text_input('Ciudad', "Guadalajara")
        input_country = st.text_input('País', "México")

        #drive = st.checkbox('¿Vas en auto?')
        findmeabike = st.button('¡Encuéntrame una bici!', type = 'primary')

        # Logic
        if findmeabike:
            if input_street != "":
                iamhere = geocode(input_street + " " + input_city + " " + input_country)

                if iamhere == "":
                    st.subheader(':red[Error] Dirección inválida.')
            else:
                st.subheader(':red[Error] Ingresa una calle para buscar la bici más cercana.')
    elif bike_method == 'Dejar':
        st.header('¿Dónde andas?')
        input_street_return = st.text_input('Calle', "")
        input_city_return = st.text_input('Ciudad', "Guadalajara")
        input_country_return = st.text_input('País', "México")

        findmeadock = st.button('¡Encuéntrame un dock!', type = 'primary')

        # Logic
        if findmeadock:
            if input_street_return != "":
                iamhere_return = geocode(input_street_return + " " + input_city_return + " " + input_country_return)

                if iamhere_return == "":
                    st.subheader(':red[Error] Dirección inválida.')
            else:
                st.subheader(':red[Error] Ingresa una calle para buscar la estación más cercana.')


if (bike_method == 'Tomar' and findmeabike == False) or (bike_method == 'Dejar' and findmeadock == False):
    # Initial map display
    center = [20.6763, -103.3422] #coordinates for Guadalajara
    m = folium.Map(location = center, zoom_start = 13, tiles = 'cartodbpositron') #map w/gray background

    # Add markers for each station
    for _, row in data.iterrows():
        marker_color = get_marker_color(row['num_bikes_available'])
        folium.CircleMarker(
            location = [row['lat'], row['lon']],
            radius = 2,
            color = marker_color,
            fill = True,
            fill_color = marker_color,
            fill_opacity = 0.7,
            popup = folium.Popup(f"ID Estación: {row['station_id']}<br>"
                                f"Bicis totales disponibles: {row['num_bikes_available']}<br>"
                                f"FIT bicis disponibles: {row['FIT']}<br>"
                                f"ICONIC bicis disponibles: {row['ICONIC']}<br>"
                                f"ASTRO bicis disponibles: {row['ASTRO']}<br>", max_width = 300)
        ).add_to(m)

    folium_static(m) #display map

if findmeabike:
    if input_street != "":
        if iamhere != "":
            chosen_station = get_bike_availability(iamhere, data, input_bike_modes)

            center = iamhere
            m1 = folium.Map(location =  center, zoom_start = 16, tiles = 'cartodbpositron')
            for _, row in data.iterrows():
                marker_color = get_marker_color(row['num_bikes_available'])
                folium.CircleMarker(
                    location = [row['lat'], row['lon']],
                    radius = 2,
                    color = marker_color,
                    fill = True,
                    fill_color = marker_color,
                    fill_opacity = 0.7,
                    popup = folium.Popup(f"ID Estación: {row['station_id']}<br>"
                                        f"Bicis totales disponibles: {row['num_bikes_available']}<br>"
                                        f"FIT bicis disponibles: {row['FIT']}<br>"
                                        f"ICONIC bicis disponibles: {row['ICONIC']}<br>"
                                        f"ASTRO bicis disponibles: {row['ASTRO']}<br>", max_width = 300)
                ).add_to(m1)
            folium.Marker(
                location = iamhere,
                popup = "Tu ubicación",
                icon = folium.Icon(color = 'blue', icon = 'person', prefix = 'fa')
            ).add_to(m1)
            folium.Marker(
                location = (chosen_station[1], chosen_station[2]),
                popup = "Toma tu bici aquí",
                icon = folium.Icon(color = 'red', icon = 'bicycle', prefix = 'fa')
            ).add_to(m1)
            coordinates, duration = run_osrm(chosen_station, iamhere)
            print(coordinates)
            folium.PolyLine(
                locations = coordinates,
                color = 'blue',
                weight = 5,
                tooltip = "Te toma {} llegar aquí.".format(duration)
            ).add_to(m1)

            folium_static(m1)

            with col3:
                st.metric(label = ':green[Tiempo de viaje (min)]', value = duration)

if findmeadock:
    if input_street_return != "":
        if iamhere_return != "":
            chosen_station = get_bike_availability(iamhere_return, data, input_bike_modes)

            center = iamhere_return
            m1 = folium.Map(location =  center, zoom_start = 16, tiles = 'cartodbpositron')
            for _, row in data.iterrows():
                marker_color = get_marker_color(row['num_bikes_available'])
                folium.CircleMarker(
                    location = [row['lat'], row['lon']],
                    radius = 2,
                    color = marker_color,
                    fill = True,
                    fill_color = marker_color,
                    fill_opacity = 0.7,
                    popup = folium.Popup(f"ID Estación: {row['station_id']}<br>"
                                        f"Bicis totales disponibles: {row['num_bikes_available']}<br>"
                                        f"FIT bicis disponibles: {row['FIT']}<br>"
                                        f"ICONIC bicis disponibles: {row['ICONIC']}<br>"
                                        f"ASTRO bicis disponibles: {row['ASTRO']}<br>", max_width = 300)
                ).add_to(m1)
            folium.Marker(
                location = iamhere,
                popup = "Tu ubicación",
                icon = folium.Icon(color = 'blue', icon = 'person', prefix = 'fa')
            ).add_to(m1)
            folium.Marker(
                location = (chosen_station[1], chosen_station[2]),
                popup = "Deja tu bici aquí",
                icon = folium.Icon(color = 'red', icon = 'bicycle', prefix = 'fa')
            ).add_to(m1)
            coordinates, duration = run_osrm(chosen_station, iamhere)
            print(coordinates)
            folium.PolyLine(
                locations = coordinates,
                color = 'blue',
                weight = 5,
                tooltip = "Te toma {} llegar aquí.".format(duration)
            ).add_to(m1)

            folium_static(m1)

            with col3:
                st.metric(label = ':green[Tiempo de viaje (min)]', value = duration)