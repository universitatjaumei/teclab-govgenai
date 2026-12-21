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

# Valor de una variable de un .env, sin ejecutarlo. Quita CR (ficheros con CRLF) y comillas.
valor_de() {
  local fichero="$1" clave="$2" por_omision="$3" v=""
  [ -f "${fichero}" ] && v="$(grep -E "^${clave}=" "${fichero}" | tail -n 1 | cut -d= -f2- | tr -d '\r' || true)"
  v="${v#\"}"; v="${v%\"}"; v="${v#\'}"; v="${v%\'}"
  printf '%s' "${v:-${por_omision}}"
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

  local usuario base cid red imagen volumen salida
  usuario="$(valor_de "${env_file}" POSTGRES_USER govgenai)"
  base="$(valor_de "${env_file}" POSTGRES_DB govgenai)"
  # Por el entorno del proceso hijo, nunca por la línea de órdenes, que `ps` deja a la vista.
  PGPASSWORD="$(valor_de "${env_file}" POSTGRES_PASSWORD govgenai_dev)"
  export PGPASSWORD

  cid="$(docker compose -f "${compose}" ps -q "${servicio}" 2>/dev/null || true)"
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
      error "POSTGRES_PASSWORD de ${env_file} no es la contraseña con la que se creó el volumen"
      error "«${volumen}». Postgres sólo la fija al crear el volumen, y el volumen es el mismo para"
      error "todos los clones de este equipo (Windows y WSL comparten el motor de Docker)."
      error ""
      error "Hay dos salidas. Este guion no ejecuta ninguna:"
      error "  1. Conservar los datos: poner en ${env_file} la contraseña con la que se creó el"
      error "     volumen (POSTGRES_PASSWORD, y las contraseñas de DATABASE_URL y DATABASE_URL_SYNC"
      error "     de server/.env)."
      error "  2. Los datos no importan: recrear el volumen. ¡Se pierden todos sus datos!"
      error "       docker compose -f ${compose##*/} down"
      error "       docker volume rm ${volumen}"
      error "       docker compose -f ${compose##*/} up -d ${servicio}"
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
