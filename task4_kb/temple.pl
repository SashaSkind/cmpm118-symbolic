% temple of the jaguar - indiana jones maze
% indy starts w/ his whip, picks up stuff in rooms,
% needs the right item to get past each hazard.
% goal: get to the idol WITH the sandbag, then get out

:- use_module(library(lists)).
:- use_module(library(ordsets)).

% --- facts ---

% passage(A, B, hazard) - goes both ways
passage(entrance,      hall_of_echoes, none).
passage(hall_of_echoes, snake_pit,     snakes).
passage(snake_pit,     flooded_cellar, none).
passage(hall_of_echoes, spider_tunnel, spiders).
passage(spider_tunnel, crypt,          darkness).
passage(crypt,         chasm_ledge,    none).
passage(chasm_ledge,   sun_gate,       chasm).
passage(sun_gate,      idol_chamber,   sealed_door).
passage(hall_of_echoes, idol_chamber,  poison_darts).  % shortcut... dont
passage(boulder_run,   waterfall_exit, none).

% one way only, no going back up
slide(idol_chamber, boulder_run).

% items lying around
item_in(hall_of_echoes, torch).
item_in(flooded_cellar, sandbag).
item_in(crypt,          sun_amulet).

% what indy brings in
starts_with(whip).

% which item gets you past which hazard
counters(snakes,       torch).   % "Snakes. Why'd it have to be snakes?"
counters(spiders,      torch).
counters(darkness,     torch).
counters(chasm,        whip).
counters(sealed_door,  sun_amulet).
counters(poison_darts, shield).  % theres no shield lol

% --- rules ---

% passages work both ways, slide only one way
connected(A, B, H) :- passage(A, B, H).
connected(A, B, H) :- passage(B, A, H).
connected(A, B, none) :- slide(A, B).

% grab everything in the room
collect(Room, Inv0, Inv) :-
    findall(I, item_in(Room, I), Found),
    list_to_ord_set(Found, New),
    ord_union(Inv0, New, Inv).

% ok if no hazard or we have the counter item
survives(none, _).
survives(H, Inv) :-
    counters(H, Item),
    ord_memberchk(Item, Inv).

% one safe move + pick up items
step(Room-Inv0, Next-Inv) :-
    connected(Room, Next, H),
    survives(H, Inv0),
    collect(Next, Inv0, Inv).

% keep stepping until goal, Rooms = rooms we walked into
walk(Goal-Inv, Goal, [], Inv).
walk(State, Goal, [Next|Rest], Inv) :-
    step(State, Next-Inv1),
    walk(Next-Inv1, Goal, Rest, Inv).

% tries 0 moves, then 1, 2... so shortest route comes first
% can revisit rooms (needed to go back for items)
% max 20 moves otherwise it loops forever when theres no way
route(Start, Goal, Inv0, Need, Inv, [Start|Rooms]) :-
    list_to_ord_set(Inv0, S0),
    collect(Start, S0, S1),
    list_to_ord_set(Need, NeedSet),
    between(0, 20, N),
    length(Rooms, N),
    walk(Start-S1, Goal, Rooms, Inv),
    ord_subset(NeedSet, Inv).

% idol w/ sandbag, then escape
mission(Path) :-
    findall(I, starts_with(I), Start),
    once(route(entrance, idol_chamber, Start, [sandbag], Inv, ToIdol)),
    once(route(idol_chamber, waterfall_exit, Inv, [], _, [_|Escape])),
    append(ToIdol, Escape, Path).

% what item you need for a dangerous passage
blocked_by(From, To, Hazard, Item) :-
    connected(From, To, Hazard),
    Hazard \== none,
    counters(Hazard, Item).

% hazards you cant get past (item not anywhere)
unbeatable(Hazard) :-
    counters(Hazard, Item),
    \+ starts_with(Item),
    \+ item_in(_, Item).
