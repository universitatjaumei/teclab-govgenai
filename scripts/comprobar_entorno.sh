#!/usr/bin/env bash
# Comprobaciones del entorno de desarrollo (#425). Sólo comprueba y explica: no modifica nada.
#
# Uso:
#   scripts/comprobar_entorno.sh clon [RUTA]
#       En WSL, falla si el clon (por omisión, éste) está bajo /mnt/. Un clon en /mnt/c mezcla
#       los dos entornos: CRLF, node_modules y .venv de otro sistema, entre 5 y 10 veces más
#       lento y sin recarga en caliente.
#
#   scripts/comprobar_entorno.sh contrasena [--env-file F] [--compose-file F] [--servicio S]
#       Comprueba que POSTGRES_PASSWORD del .env es la del volumen de Postgres. Postgres sólo la
#       fija al crear el volumen, y el volumen tiene nombre fijo. Si no coincide, lo explica y
#       propone las dos salidas, con las órdenes escritas. NUNCA borra el volumen por su cuenta.
#       Si el contenedor de Postgres no está en marcha, no hay nada que comprobar y sale bien.

set -euo pipefail

error() { printf 'ERROR: %s\n' "$*" >&2; }

# Sin `dirname`: el guion tiene que informar aunque falten utilidades del sistema.
case "${BASH_SOURCE[0]}" in
  */*) AQUI="${BASH_SOURCE[0]%/*}" ;;
  *) AQUI="." ;;
esac
RAIZ="$(cd "${AQUI}/.." && pwd -P)"

comprobar_clon() {
  local ruta="${1:-${RAIZ}}"
  # WSL_DISTRO_NAME lo define WSL en todas sus sesiones. Fuera de WSL, /mnt/ es un montaje corriente.
  if [ -n "${WSL_DISTRO_NAME:-}" ]; then
    case "${ruta}/" in
      /mnt/*/*)
        error "el clon está en ${ruta}, bajo /mnt/ (el disco de Windows visto desde WSL)."
        error "Eso mezcla los dos entornos: CRLF, node_modules y .venv de otro sistema, entre"
        error "5 y 10 veces más lento y sin recarga en caliente."
        error "Clonar de nuevo dentro del sistema de ficheros de WSL, por ejemplo en ~/:"
        error "  git clone https://github.com/universitatjaumei/teclab-govgenai.git ~/teclab-govgenai"
        return 1
        ;;
    esac
  fi
}

# Deja en UTF8 los bytes UTF-8 del punto de código $1 (sin depender de la configuración regional).
utf8_de() {
  local cp="$1" f
  if [ "${cp}" -lt 128 ]; then
    f="$(printf '\\x%02x' "${cp}")"
  elif [ "${cp}" -lt 2048 ]; then
    f="$(printf '\\x%02x\\x%02x' $((192 | (cp >> 6))) $((128 | (cp & 63))))"
  elif [ "${cp}" -lt 65536 ]; then
    f="$(printf '\\x%02x\\x%02x\\x%02x' $((224 | (cp >> 12))) $((128 | ((cp >> 6) & 63))) $((128 | (cp & 63))))"
  else
    f="$(printf '\\x%02x\\x%02x\\x%02x\\x%02x' $((240 | (cp >> 18))) $((128 | ((cp >> 12) & 63))) $((128 | ((cp >> 6) & 63))) $((128 | (cp & 63))))"
  fi
  printf -v UTF8 "${f}"
}

# Valor que Compose resuelve para una variable de entorno de un servicio, leído de la salida de
# `docker compose config --format json` (una clave por línea). No es una lectura propia del .env:
# Compose acepta comentarios al final de línea, `export`, espacios alrededor del `=`, interpolación
# y escapes, y una lectura con `grep` y `cut` acaba con otra contraseña y recomienda recrear un
# volumen que no había por qué tocar (#425). Uso: valor_resuelto JSON SERVICIO CLAVE POR_OMISION.
valor_resuelto() {
  local json="$1" servicio="$2" clave="$3" por_omision="$4" linea v out="" i c sig h cp baja
  linea="$(printf '%s\n' "${json}" \
    | awk -v s="${servicio}" '$0 ~ "^    \""s"\": \\{" {en=1; next} en && /^    }/ {exit} en' \
    | grep -E "^ *\"${clave}\": \"" | head -n 1 || true)"
  if [ -z "${linea}" ]; then
    printf '%s' "${por_omision}"
    return 0
  fi
  v="${linea#*\": \"}"
  v="${v%,}"
  v="${v%\"}"
  # Se decodifica la cadena JSON entera: \" \\ \/ \b \f \n \r \t y \uXXXX (con pares sustitutos),
  # y `$$`, con que `config` escribe cada `$` literal para poder volver a interpolarse.
  i=0
  while [ "${i}" -lt "${#v}" ]; do
    c="${v:i:1}"
    if [ "${c}" = "\\" ]; then
      sig="${v:i+1:1}"
      case "${sig}" in
        b) out+=$'\b' ;;
        f) out+=$'\f' ;;
        n) out+=$'\n' ;;
        r) out+=$'\r' ;;
        t) out+=$'\t' ;;
        u)
          h="${v:i+2:4}"
          if [[ "${h}" =~ ^[0-9a-fA-F]{4}$ ]]; then
            cp=$((16#${h}))
            i=$((i + 6))
            baja="${v:i+2:4}"
            if [ "${cp}" -ge 55296 ] && [ "${cp}" -le 56319 ] && [ "${v:i:2}" = "\\u" ] \
              && [[ "${baja}" =~ ^[dD][c-fC-F][0-9a-fA-F]{2}$ ]]; then
              cp=$((65536 + ((cp - 55296) << 10) + (16#${baja} - 56320)))
              i=$((i + 6))
            fi
            utf8_de "${cp}"
            out+="${UTF8}"
            continue
          fi
          out+="\\u"
          ;;
        *) out+="${sig}" ;;
      esac
      i=$((i + 2))
    elif [ "${c}" = '$' ] && [ "${v:i+1:1}" = '$' ]; then
      out+='$'
      i=$((i + 2))
    else
      out+="${c}"
      i=$((i + 1))
    fi
  done
  printf '%s' "${out:-${por_omision}}"
}

comprobar_contrasena() {
  local env_file="${RAIZ}/.env" compose="${RAIZ}/docker-compose.yml" servicio="postgres"
  while [ $# -gt 0 ]; do
    case "$1" in
      --env-file)     env_file="${2:?--env-file necesita un valor}"; shift 2 ;;
      --compose-file) compose="${2:?--compose-file necesita un valor}"; shift 2 ;;
      --servicio)     servicio="${2:?--servicio necesita un valor}"; shift 2 ;;
      *) error "opción desconocida: $1"; return 2 ;;
    esac
  done

  local usuario base cid red imagen volumen salida config
  local args=(-f "${compose}")
  [ -f "${env_file}" ] && args+=(--env-file "${env_file}")
  # Las órdenes que se proponen actúan sobre la misma configuración que la comprobación: mismo
  # fichero Compose y mismo .env, escapados para poder pegarse tal cual.
  local orden_compose
  orden_compose="docker compose$(printf ' %q' "${args[@]}")"
  # `config` imprime todas las contraseñas del proyecto: se captura y no se reenvía a ninguna parte.
  if ! config="$(docker compose "${args[@]}" config --format json 2>/dev/null)"; then
    error "docker compose no ha podido resolver la configuración de ${compose##*/}"
    error "(¿Docker parado o fichero Compose no válido?): no se comprueba la contraseña."
    error "Para ver el motivo: ${orden_compose} config"
    return 1
  fi
  usuario="$(valor_resuelto "${config}" "${servicio}" POSTGRES_USER govgenai)"
  base="$(valor_resuelto "${config}" "${servicio}" POSTGRES_DB govgenai)"
  # Por el entorno del proceso hijo, nunca por la línea de órdenes, que `ps` deja a la vista.
  PGPASSWORD="$(valor_resuelto "${config}" "${servicio}" POSTGRES_PASSWORD govgenai_dev)"
  export PGPASSWORD

  # Un `ps` que falla (Docker parado, fichero no válido) no es lo mismo que «no hay contenedor».
  if ! cid="$(docker compose "${args[@]}" ps -q "${servicio}" 2>/dev/null)"; then
    error "docker compose no ha podido consultar el estado de «${servicio}»: no se comprueba la contraseña."
    error "Para ver el motivo: ${orden_compose} ps ${servicio}"
    return 1
  fi
  if [ -z "${cid}" ]; then
    printf 'Contraseña de Postgres: sin comprobar (el contenedor «%s» no está en marcha).\n' "${servicio}"
    return 0
  fi

  red="$(docker inspect -f '{{range $n, $_ := .NetworkSettings.Networks}}{{$n}} {{end}}' "${cid}")"
  red="${red%% *}"
  imagen="$(docker inspect -f '{{.Config.Image}}' "${cid}")"
  volumen="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "${cid}")"

  # Contenedor efímero en la red de Postgres: entra por TCP y con contraseña. Un `exec` dentro del
  # propio contenedor entraría por conexión local de confianza y aceptaría cualquier contraseña.
  if salida="$(docker run --rm --network "${red}" -e PGPASSWORD "${imagen}" \
      psql -h "${servicio}" -U "${usuario}" -d "${base}" -w -tAc 'select 1' 2>&1)"; then
    printf 'Contraseña de Postgres: coincide con la del volumen.\n'
    return 0
  fi

  case "${salida}" in
    *"password authentication failed"*)
      error "Postgres ha rechazado la contraseña que Compose resuelve para POSTGRES_PASSWORD a partir"
      error "de ${env_file}. Lo habitual es que no sea la contraseña con la que se creó el volumen"
      error "«${volumen}»: Postgres sólo la fija al crear el volumen, y el volumen es el mismo para"
      error "todos los clones de este equipo (Windows y WSL comparten el motor de Docker). Pero el"
      error "rechazo no prueba que el .env esté mal: antes de recrear nada, comprobar que no hay una"
      error "POSTGRES_PASSWORD exportada en la shell: Compose le da precedencia sobre el .env."
      error ""
      error "Hay dos salidas. Este guion no ejecuta ninguna:"
      error "  1. Conservar los datos: poner en ${env_file} la contraseña con la que se creó el"
      error "     volumen (POSTGRES_PASSWORD, y las contraseñas de DATABASE_URL y DATABASE_URL_SYNC"
      error "     de server/.env). Es la primera que conviene probar."
      error "  2. Los datos no importan: recrear el volumen. ¡Se pierden todos sus datos!"
      error "       ${orden_compose} down"
      error "       docker volume rm ${volumen}"
      error "       ${orden_compose} up -d ${servicio}"
      return 1
      ;;
    *)
      error "no se pudo comprobar la contraseña de Postgres. Respuesta del cliente:"
      error "  ${salida}"
      return 1
      ;;
  esac
}

orden="${1:-}"
[ $# -gt 0 ] && shift
case "${orden}" in
  clon) comprobar_clon "$@" ;;
  contrasena) comprobar_contrasena "$@" ;;
  *)
    error "uso: scripts/comprobar_entorno.sh clon [RUTA] | contrasena [--env-file F] [--compose-file F]"
    exit 2
    ;;
esac
