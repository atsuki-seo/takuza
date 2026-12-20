#!/bin/sh
# Checks the TLA+ model of the execution model with TLC.
#
#   tools/model/check.sh               TLC finds no violation and at least one state
#   tools/model/check.sh --mutants     each mutant violates the property its .cfg names
#   tools/model/check.sh --witnesses   TLC violates each witness, so the model reaches it
#
# --config FILE uses other bounds than ExecutionModel.cfg, such as
# ExecutionModelLocal.cfg. JAVA and TLA2TOOLS locate TLC. TLC writes its
# output and its state files to a temporary folder, never to the tree.
set -u
here=$(cd "$(dirname "$0")" && pwd)
: "${JAVA:=$HOME/.local/share/takuza-tla/jdk-21.0.13.1+2/bin/java}"
: "${TLA2TOOLS:=$HOME/.local/share/takuza-tla/tla2tools.jar}"
WITNESSES="SimultaneousResolved AskAnswered EndedByMoveLimit TriggerRan EndedByClause TimedOut TimedOutAsk TimedOutSim Replaced"

mode=model
config=$here/ExecutionModel.cfg
while [ $# -gt 0 ]; do
    case $1 in
        --mutants) mode=mutants ;;
        --witnesses) mode=witnesses ;;
        --config) shift; config=$(cd "$(dirname "$1")" && pwd)/$(basename "$1") ;;
        *) echo "usage: $0 [--mutants | --witnesses] [--config FILE]" >&2; exit 2 ;;
    esac
    shift
done
for f in "$JAVA" "$TLA2TOOLS" "$config"; do
    [ -e "$f" ] || { echo "missing: $f (set JAVA and TLA2TOOLS)" >&2; exit 2; }
done

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$here/ExecutionModel.tla" "$here"/mutants/*.tla "$work/"

# tlc NAME MODULE CFG: runs TLC, keeps its output in $work/NAME.out, and
# prints the exit code.
tlc() {
    (cd "$work" && "$JAVA" -XX:+UseParallelGC -cp "$TLA2TOOLS" tlc2.TLC \
        -workers auto -noGenerateSpecTE -cleanup -metadir "$work/states-$1" \
        -config "$3" "$2.tla" >"$work/$1.out" 2>&1)
    echo $?
}

summary() {
    grep -oE '[0-9]+ distinct states found' "$work/$1.out" | tail -1
    grep -oE 'Finished in [^ ]+' "$work/$1.out" | tail -1
}

fail() {
    echo "FAIL $1: $2"
    grep -E '^Error' "$work/$1.out"
    grep -vE '^(Parsing|Semantic|Linting|Error)' "$work/$1.out" | tail -30
    status=1
}

status=0
case $mode in
model)
    code=$(tlc model ExecutionModel "$config")
    states=$(grep -oE '[0-9]+ distinct states found' "$work/model.out" | tail -1 | cut -d' ' -f1)
    if [ "$code" = 0 ] && grep -q 'No error has been found' "$work/model.out" && [ "${states:-0}" -gt 0 ]; then
        echo "PASS model: No error has been found, $(summary model | tr '\n' ' ')"
    else
        fail model "TLC exited $code"
    fi
    ;;
mutants)
    for m in "$here"/mutants/*.tla; do
        name=$(basename "$m" .tla)
        expect=$(sed -n 's/^\\\* expect: //p' "$here/mutants/$name.cfg")
        cat "$config" "$here/mutants/$name.cfg" >"$work/$name.cfg"
        code=$(tlc "$name" "$name" "$work/$name.cfg")
        got=$(sed -n 's/^Error: Invariant \([A-Za-z]*\) is violated.*/\1/p' "$work/$name.out" | head -1)
        if [ -n "$expect" ] && [ "$got" = "$expect" ]; then
            echo "PASS mutant $name: violates $got, $(summary "$name" | tr '\n' ' ')"
        else
            fail "$name" "expected a violation of ${expect:-?}, got ${got:-none} (TLC exited $code)"
        fi
    done
    ;;
witnesses)
    for w in $WITNESSES; do
        sed '/^INVARIANT/,$d' "$config" >"$work/$w.cfg"
        printf 'INVARIANT %s\n' "$w" >>"$work/$w.cfg"
        code=$(tlc "$w" ExecutionModel "$work/$w.cfg")
        if grep -q "^Error: Invariant $w is violated" "$work/$w.out"; then
            echo "PASS witness $w: reached, $(summary "$w" | tr '\n' ' ')"
        else
            fail "$w" "the model never reaches the witness (TLC exited $code)"
        fi
    done
    ;;
esac
exit $status
