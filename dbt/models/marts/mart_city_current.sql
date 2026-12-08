{{ config(materialized="table") }}

/*
Latest conditions per city as of right now — the "what's the weather now"
mart. observed_at is in the city's local time, so "now" is the current
UTC time shifted by the city's utc_offset_seconds; hours after that are
forecast, not current, and are excluded.
*/

with latest as (
    select
        *,
        row_number() over (
            partition by city_slug order by observed_at desc
        ) as rn
    from {{ ref("stg_weather_hourly") }}
    where observed_at <= current_timestamp + utc_offset_seconds * interval 1 second
)

select
    city_slug,
    city_name,
    country,
    observed_at,
    temperature_c,
    humidity_pct,
    precipitation_mm,
    weather_code,
    wind_speed_kmh,
    fetched_at
from latest
where rn = 1
