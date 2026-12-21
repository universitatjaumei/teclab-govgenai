#!/usr/bin/env bash
# Comprobaciones del entorno de desarrollo (#425). Sólo comprueba y explica: no modifica nada.
#
# Uso:
#   scripts/comprobar_entorno.sh clon [RUTA]
#       En WSL, falla si el clon (por omisión, éste) está bajo /mnt/. Un clon en /mnt/c mezcla
#       los dos entornos: CRLF, node_modules y .venv de otro sistema, entre 5 y 10 veces más
#       lento y sin recarga en caliente.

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

orden="${1:-}"
[ $# -gt 0 ] && shift
case "${orden}" in
  clon) comprobar_clon "$@" ;;
  *)
    error "uso: scripts/comprobar_entorno.sh clon [RUTA]"
    exit 2
    ;;
esac
