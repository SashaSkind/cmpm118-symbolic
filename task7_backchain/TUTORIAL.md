# backward chaining tutorial

a KB has facts (`item_in(crypt, sun_amulet).`) and rules (`has(I) :- item_in(R, I), visit(R).` = Indy has I if its in a room he can visit). 2 ways to use them:

| | forward chaining | backward chaining |
|---|---|---|
| starts from | the facts | the question |
| does | applies every rule until nothing new | finds a rule for the goal, then proves its body |
| good for | "what follows from all this" | "is this true, and why" |
| used in | task 3 infer, databases | prolog, my backchain.py |

## how backchain.py works
to prove a goal like `visit(crypt)`:
1. go through facts and rules. rename the rule's variables every time so X in one rule doesnt clash with X in another
2. unify the goal with the rule head. `visit(crypt)` and `visit(B)` match with B = crypt. `p(X, X)` and `p(a, b)` dont. occurs check stops `X = f(X)`
3. prove everything in the body left to right. a fact has no body so its done
4. if something fails, backtrack and try the next rule (python generators do this)
5. remember which rule proved what = the proof tree, thats the explanation

loops: `visit(crypt)` needs `visit(spider_tunnel)` which can need `visit(crypt)` again and it goes forever. so if a goal is the same as one im already proving, skip it. swipl does the same with `:- table`

## example
```
$ python3 backchain.py "visit(idol_chamber)"
?- visit(idol_chamber).   true  (560 rule tries)
    visit(idol_chamber)
      connected(sun_gate, idol_chamber, sealed_door)
        passage(sun_gate, idol_chamber, sealed_door)  (fact)
      counters(sealed_door, sun_amulet)  (fact)
      has(sun_amulet)
        item_in(crypt, sun_amulet)  (fact)
        visit(crypt)
          ...
```
read it top down: he can reach the idol bc the sun gate connects to it through the sealed door, the amulet opens it, and he can get the amulet bc its in the crypt which he can reach bc...

## tests (python3 test_backchain.py, 19 checks)
- unification cases
- backward finds exactly the same as forward chaining for visit, has, needs, connected
- same true/false as swipl on 8 questions using the same temple_kb.pl
- a graph with a cycle finishes

limitation: plain rules say what Indy can reach, not in what order. so "idol with sandbag" is true here even if order matters (task 4 route and task 6 LTL do order)
