{{ config(materialized="view") }}

/*
Staging: typed, deduplicated hourly weather.
Keeps the latest fetched copy when the same (city, hour) was ingested twice.
*/

with ranked as (
    select
        city_slug,
        city_name,
        country,
        latitude,
        longitude,
        cast(observed_at as timestamp) as observed_at,
        cast(temperature_2m as double) as temperature_c,
        cast(relative_humidity_2m as integer) as humidity_pct,
        cast(precipitation_mm as double) as precipitation_mm,
        cast(weather_code as integer) as weather_code,
        cast(wind_speed_10m as double) as wind_speed_kmh,
        cast(utc_offset_seconds as integer) as utc_offset_seconds,
        fetched_at,
        row_number() over (
            partition by city_slug, observed_at
            order by fetched_at desc
        ) as rn
    from {{ source("openmeteo_raw", "raw_weather_hourly") }}
    where temperature_2m is not null
)

select
    city_slug,
    city_name,
    country,
    latitude,
    longitude,
    observed_at,
    temperature_c,
    humidity_pct,
    precipitation_mm,
    weather_code,
    wind_speed_kmh,
    utc_offset_seconds,
    fetched_at
from ranked
where rn = 1
