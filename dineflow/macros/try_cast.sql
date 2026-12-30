{# Cast text to a number, returning NULL instead of failing on junk values.
   Snowflake has TRY_TO_NUMBER / TRY_TO_DECIMAL built in; Postgres does not. #}

{% macro try_to_number(column) -%}
    {{ adapter.dispatch('try_to_number', 'dineflow')(column) }}
{%- endmacro %}

{% macro default__try_to_number(column) -%}
    TRY_TO_NUMBER({{ column }})
{%- endmacro %}

{% macro postgres__try_to_number(column) -%}
    CASE WHEN TRIM({{ column }}) ~ '^[+-]?[0-9]{1,18}([.][0-9]*)?$'
         THEN ROUND(TRIM({{ column }})::NUMERIC)::BIGINT END
{%- endmacro %}


{% macro try_to_decimal(column, precision, scale) -%}
    {{ adapter.dispatch('try_to_decimal', 'dineflow')(column, precision, scale) }}
{%- endmacro %}

{% macro default__try_to_decimal(column, precision, scale) -%}
    TRY_TO_DECIMAL({{ column }}, {{ precision }}, {{ scale }})
{%- endmacro %}

{% macro postgres__try_to_decimal(column, precision, scale) -%}
    CASE WHEN TRIM({{ column }}) ~ '^[+-]?[0-9]{1,{{ precision - scale }}}([.][0-9]*)?$'
         THEN ROUND(TRIM({{ column }})::NUMERIC, {{ scale }}) END
{%- endmacro %}
