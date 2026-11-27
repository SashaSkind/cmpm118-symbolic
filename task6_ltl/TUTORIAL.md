# LTL tutorial (Indiana Jones edition)

LTL (linear temporal logic) is logic about order over time. normal logic says "Indy has the sandbag", LTL can say "Indy has the sandbag **before** he reaches the idol". a run is a list of states, here the rooms Indy walks through + what he carries, and a formula is true or false for that run

## operators

| op | read as | example | meaning |
|---|---|---|---|
| `X p` | next | `X idol` | next room is the idol chamber |
| `F p` | eventually | `F exit` | at some point he reaches the exit |
| `G p` | always | `G whip` | he has the whip the whole time |
| `p U q` | until | `!idol U sandbag` | no idol chamber until he has the sandbag |

plus `!` `&` `|` `->`. nesting:
- `G(hall -> X !idol)`: never take the dart shortcut
- `G(sandbag -> G sandbag)`: once he has the sandbag he keeps it
- `F(idol & sandbag & F exit)`: the whole mission

routes end, so this is really LTLf (finite traces): at the last step `X p` is false and `G p` only checks whats left

## tool 1: Spot
```bash
brew install spot
ltlfilt -f '!idol U sandbag'                                             # parses?
ltlfilt -f 'G(snakes -> F exit)' --equivalent-to 'F snakes -> F exit'    # nothing printed = not the same
ltl2tgba -f 'F idol & G !snakes' --stats='%s states'                     # formula → automaton
```

## tool 2: my prolog checker (ltl.pl)
formulas are prolog terms: `at(Room)`, `has(Item)`, `not`, `and`, `or`, `implies`, `x`, `f`, `g`, `u`. it loads the task 4 temple
```prolog
?- mission(R), holds(u(not(at(idol_chamber)), has(sandbag)), R).        % true
?- plan(entrance, waterfall_exit, u(not(at(snake_pit)), at(crypt)), R).  % shortest route that follows the rule
?- demo.                                                                 % all rules on 3 routes
```
cool part: `plan` with just `F(idol & sandbag) & F exit` finds the full 12 move mission by itself, the spec is the mission

## llms + LTL (nl2ltl.py)
10 english rules → local llm writes a formula → spot checks if its the same as my answer key. parse errors go back to the llm to fix

| model | correct |
|---|---|
| gemma4:e4b | 3/10 |
| llama3.1:8b | 4/10 |

both got F and G right, mixed up until / next / "once... forever". gemma answered in latex sometimes and kept doing it after getting the error back

## run it
```bash
brew install swi-prolog spot
swipl -g demo -t halt ltl.pl
python3 nl2ltl.py --models gemma4:e4b llama3.1:8b     # needs ollama
```
