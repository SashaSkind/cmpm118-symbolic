% linear temporal logic (LTL) on indy's routes
% routes are finite, so this is LTL on finite traces (LTLf):
% at the last step, x(F) is false and g(F) only looks at what's left
%
% formulas:
%   at(Room)  has(Item)              - atoms, true in one state
%   not(F)  and(F,G)  or(F,G)  implies(F,G)
%   x(F)       next state F
%   f(F)       F eventually (now or later)
%   g(F)       F always (now and every later state)
%   u(F,G)     F until G (G happens, F holds every step before it)

:- ensure_loaded('../task4_kb/temple.pl').

% --- turn a route into states s(Room, Inventory) ---

trace([Room|Rooms], Inv0, [s(Room, Inv)|States]) :-
    list_to_ord_set(Inv0, S0),
    collect(Room, S0, Inv),
    trace_rest(Rooms, Inv, States).

trace_rest([], _, []).
trace_rest([Room|Rooms], Inv0, [s(Room, Inv)|States]) :-
    collect(Room, Inv0, Inv),
    trace_rest(Rooms, Inv, States).

% --- does formula F hold at position I of the trace ---

sat(at(R), T, I) :- nth0(I, T, s(R, _)).
sat(has(X), T, I) :- nth0(I, T, s(_, Inv)), ord_memberchk(X, Inv).
sat(not(F), T, I) :- \+ sat(F, T, I).
sat(and(A, B), T, I) :- sat(A, T, I), sat(B, T, I).
sat(or(A, B), T, I) :- ( sat(A, T, I) -> true ; sat(B, T, I) ).
sat(implies(A, B), T, I) :- sat(or(not(A), B), T, I).
sat(x(F), T, I) :- J is I + 1, length(T, N), J < N, sat(F, T, J).
sat(f(F), T, I) :- length(T, N), Last is N - 1, between(I, Last, J), sat(F, T, J), !.
sat(g(F), T, I) :- length(T, N), Last is N - 1, forall(between(I, Last, J), sat(F, T, J)).
sat(u(A, B), T, I) :-
    length(T, N), Last is N - 1,
    between(I, Last, J), sat(B, T, J), !,
    forall(between(I, J, K), (K =:= J ; sat(A, T, K))).

holds(F, Route) :-
    findall(S, starts_with(S), Inv),
    trace(Route, Inv, T),
    sat(F, T, 0).

% --- planning: shortest route that makes the formula true ---
% (route/6 gives shorter routes first so the first hit is the shortest)

plan(From, To, F, Route) :-
    findall(S, starts_with(S), Inv),
    route(From, To, Inv, [], _, Route),
    holds(F, Route), !.

% --- the specs ---

% the whole mission as ltl, no special mission rule needed
spec(mission, and(f(and(at(idol_chamber), has(sandbag))), f(at(waterfall_exit)))).
% no idol until we have the sandbag
spec(sandbag_first, u(not(at(idol_chamber)), has(sandbag))).
% never take the dart shortcut (hall then idol right after)
spec(no_darts, g(implies(at(hall_of_echoes), not(x(at(idol_chamber)))))).
% once in the boulder run, never back in the idol chamber
spec(no_going_back, g(implies(at(boulder_run), g(not(at(idol_chamber)))))).
% always holding the whip
spec(keep_whip, g(has(whip))).
% visit the crypt before the snake pit (weird but its a constraint)
spec(crypt_before_snakes, u(not(at(snake_pit)), at(crypt))).

% some routes to check (darts one is not walkable, just a test trace)
example(mission_route, R) :- mission(R).
example(shortest_to_idol, R) :- once(route(entrance, idol_chamber, [whip], [], _, R)).
example(dart_run, [entrance, hall_of_echoes, idol_chamber, boulder_run, waterfall_exit]).

demo :-
    format("~nchecking specs on routes:~n"),
    forall(example(Name, R),
           ( format("~n~w: ~w~n", [Name, R]),
             forall(spec(S, F),
                    ( holds(F, R) -> format("   ok    ~w~n", [S])
                    ; format("   FAIL  ~w~n", [S]) )) )),
    format("~nplanning from specs (entrance -> waterfall_exit):~n"),
    forall(member(S, [mission, crypt_before_snakes]),
           ( spec(S, F),
             ( plan(entrance, waterfall_exit, F, R)
             -> length(R, L), M is L - 1, format("~n~w (~w moves):~n   ~w~n", [S, M, R])
             ;  format("~n~w: no route~n", [S]) ) )).
