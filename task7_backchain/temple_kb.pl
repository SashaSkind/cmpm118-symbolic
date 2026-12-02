% temple from task4 as plain horn clauses (no lists, no findall)
% so backward chaining can do it. works in python AND in swipl.
%
% big difference from task4: this ignores ORDER. "visit" means
% "indy can get there at some point", items once found stay found.
% thats fine for reachability, but it cant say "sandbag BEFORE idol"
% (task4 route/6 and task6 LTL handle order)

:- table visit/1, has/1.   % swipl only: stops the same loops my loop check stops

passage(entrance, hall_of_echoes, none).
passage(hall_of_echoes, snake_pit, snakes).
passage(snake_pit, flooded_cellar, none).
passage(hall_of_echoes, spider_tunnel, spiders).
passage(spider_tunnel, crypt, darkness).
passage(crypt, chasm_ledge, none).
passage(chasm_ledge, sun_gate, chasm).
passage(sun_gate, idol_chamber, sealed_door).
passage(hall_of_echoes, idol_chamber, poison_darts).
passage(boulder_run, waterfall_exit, none).
slide(idol_chamber, boulder_run).
item_in(hall_of_echoes, torch).
item_in(flooded_cellar, sandbag).
item_in(crypt, sun_amulet).
starts_with(whip).
counters(snakes, torch).
counters(spiders, torch).
counters(darkness, torch).
counters(chasm, whip).
counters(sealed_door, sun_amulet).
counters(poison_darts, shield).

connected(A, B, H) :- passage(A, B, H).
connected(A, B, H) :- passage(B, A, H).
connected(A, B, none) :- slide(A, B).

% rooms indy can get to
visit(entrance).
visit(B) :- connected(A, B, none), visit(A).
visit(B) :- connected(A, B, H), counters(H, I), has(I), visit(A).

% items indy can get
has(I) :- starts_with(I).
has(I) :- item_in(R, I), visit(R).

% what item a passage needs
needs(A, B, I) :- connected(A, B, H), counters(H, I).

% can he get the idol w/ the sandbag and get out (ignoring order)
idol_heist :- visit(idol_chamber), has(sandbag), visit(waterfall_exit).
