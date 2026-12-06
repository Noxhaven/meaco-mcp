# Source from project scripts: export .env without blanking existing variables.
# Compatible with macOS bash 3.2.
load_dotenv_preserve() {
  local dotenv="${1:-.env}"
  [[ -f "$dotenv" ]] || return 0
  local line key val
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      ''|\#*) continue ;;
      *=*)
        key="${line%%=*}"
        val="${line#*=}"
        key="${key%"${key##*[![:space:]]}"}"
        key="${key#"${key%%[![:space:]]*}"}"
        if [[ -z "$key" ]]; then
          continue
        fi
        if [[ -z "$val" ]]; then
          continue
        fi
        if [[ -n "${!key:-}" ]]; then
          continue
        fi
        export "${key}=${val}"
        ;;
    esac
  done <"$dotenv"
}