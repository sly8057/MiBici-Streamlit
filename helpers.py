import urllib
import json
import pandas as pd
import datetime as dt
from geopy.distance import geodesic
from geopy.geocoders import Nominatim
import requests
import streamlit as st

@st.cache_data  # Cache the function's output to improve performance
def query_station_status(url):
    """Queries MiBici station status and flattens vehicle type arrays into columns."""
    with urllib.request.urlopen(url) as data_url:
        data = json.loads(data_url.read().decode())

    stations_raw = data['data']['stations']
    processed_stations = []

    for s in stations_raw:
        # Filtrar de raíz si la estación no está operando
        if not s.get('is_renting', True) or not s.get('is_returning', True):
            continue

        # Crear diccionario base plano
        station_dict = {
            'station_id': s['station_id'],
            'num_bikes_available': s['num_vehicles_available'],
            'num_docks_available': s['num_docks_available'],
            # Corregido: Guardamos el string tal cual para convertirlo al final
            'last_reported': s.get('last_reported', None),
            'FIT': 0,
            'ICONIC': 0,
            'ASTRO': 0
        }

        # Extraer dinámicamente los contadores de cada tipo de vehículo real de MiBici
        for v_type in s.get('vehicle_types_available', []):
            v_id = v_type['vehicle_type_id']
            if v_id in station_dict:
                station_dict[v_id] = v_type['count']

        processed_stations.append(station_dict)

    df = pd.DataFrame(processed_stations)
    
    if df.empty:
        return df

    # Corregido: Convertimos toda la columna usando Pandas que entiende el formato ISO con "Z"
    df['last_reported'] = pd.to_datetime(df['last_reported'], errors='coerce')
    
    df = df.drop_duplicates(['station_id', 'last_reported'])
    
    # Corregido: También interpretamos la fecha de actualización general como texto ISO
    last_updated_time = pd.to_datetime(data['last_updated'], errors='coerce')
    df['time'] = last_updated_time
    df = df.set_index('time')
    
    return df

def get_station_latlon(url):
    """Retrieves and formats the latitude and longitude of the stations."""
    with urllib.request.urlopen(url) as data_url:
        latlon = json.loads(data_url.read().decode())
    latlon = pd.DataFrame(latlon['data']['stations'])
    return latlon

def join_latlon(df1, df2):
    """Merges real-time status with station locations."""
    df = df1.merge(df2[['station_id', 'lat', 'lon']], how='left', on='station_id')
    return df

def get_marker_color(num_bikes_available):
    """Determines marker color based on the number of bikes available."""
    if num_bikes_available > 3:
        return 'green'
    elif 0 < num_bikes_available <= 3:
        return 'yellow'
    else:
        return 'red'

def geocode(address):
    """Geocodes an address to latitude and longitude."""
    geolocator = Nominatim(user_agent="mibici-dash-app")
    try:
        location = geolocator.geocode(address)
        if location is None:
            return ''
        return (location.latitude, location.longitude)
    except Exception:
        return ''

def get_bike_availability(latlon, df, input_bike_modes):
    """Calculates distance efficiently and finds the closest station with matching bikes."""
    df_filtered = df.copy()
    
    # Vectorización rápida en lugar de bucle 'while'
    df_filtered['distance'] = df_filtered.apply(
        lambda row: geodesic(latlon, (row['lat'], row['lon'])).km, axis=1
    )
    
    # Filtrado según la selección de la interfaz de Streamlit
    if len(input_bike_modes) == 0 or len(input_bike_modes) == 2:
        df_filtered = df_filtered[df_filtered['num_bikes_available'] > 0]
    else:
        selected_mode = input_bike_modes[0]
        if selected_mode == 'FIT':
            df_filtered = df_filtered[(df_filtered['FIT'] > 0)]
        elif selected_mode == 'ICONIC':
            df_filtered = df_filtered[(df_filtered['ICONIC'] > 0)]
        elif selected_mode == 'ASTRO':
            df_filtered = df_filtered[df_filtered['ASTRO'] > 0]
            
    if df_filtered.empty:
        return None

    # Conseguir la fila con la menor distancia de forma segura
    closest_station = df_filtered.loc[df_filtered['distance'].idxmin()]
    return [closest_station['station_id'], closest_station['lat'], closest_station['lon']]

def get_dock_availability(latlon, df):
    """Calculates distance efficiently and finds the closest station with empty docks."""
    df_filtered = df.copy()
    
    df_filtered['distance'] = df_filtered.apply(
        lambda row: geodesic(latlon, (row['lat'], row['lon'])).km, axis=1
    )
    
    df_filtered = df_filtered[df_filtered['num_docks_available'] > 0]
    
    if df_filtered.empty:
        return None

    closest_station = df_filtered.loc[df_filtered['distance'].idxmin()]
    return [closest_station['station_id'], closest_station['lat'], closest_station['lon']]

def run_osrm(chosen_station, iamhere):
    """Fetches routing data between coordinates using OSRM."""
    if not chosen_station:
        return [], 0
        
    start = f"{iamhere[1]},{iamhere[0]}"  # lon,lat para OSRM
    end = f"{chosen_station[2]},{chosen_station[1]}"
    url = f'http://router.project-osrm.org/route/v1/driving/{start};{end}?geometries=geojson'

    headers = {'Content-type': 'application/json'}
    r = requests.get(url, headers=headers)

    if r.status_code != 200:
        return [], 0

    routejson = r.json()
    lst = routejson['routes'][0]['geometry']['coordinates']
    
    # Invertir coordenadas de [lon, lat] a [lat, lon] para Folium
    coordinates = [[coord[1], coord[0]] for coord in lst]
    duration = round(routejson['routes'][0]['duration'] / 60, 1)

    return coordinates, duration