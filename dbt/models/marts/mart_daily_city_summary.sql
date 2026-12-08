{{ config(materialized="table") }}

/*
Daily summary per city: the headline mart.
One row per city per calendar day (local city date is approximated by the
observation timestamp's date — Open-Meteo returns times in the city's own
timezone, so date(observed_at) is the city's local date).
*/

select
    city_slug,
    city_name,
    country,
    cast(observed_at as date) as summary_date,
    round(avg(temperature_c), 2) as avg_temperature_c,
    round(min(temperature_c), 2) as min_temperature_c,
    round(max(temperature_c), 2) as max_temperature_c,
    round(sum(coalesce(precipitation_mm, 0)), 2) as total_precipitation_mm,
    round(max(wind_speed_kmh), 2) as max_wind_speed_kmh,
    round(avg(humidity_pct), 1) as avg_humidity_pct,
    mode(weather_code) as dominant_weather_code,
    count(*) as hours_count,
    max(fetched_at) as updated_at
from {{ ref("stg_weather_hourly") }}
group by city_slug, city_name, country, cast(observed_at as date)
