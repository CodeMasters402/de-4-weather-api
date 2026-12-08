{#-
  Override dbt's default schema naming: without this, a model with
  +schema: marts lands in "main_marts" (target schema + custom schema).
  This macro makes the custom schema the real schema (marts, staging).
-#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{- custom_schema_name if custom_schema_name else target.schema -}}
{%- endmacro %}
