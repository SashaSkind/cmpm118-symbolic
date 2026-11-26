% the "symbolic solver" part of logic-lm
% same movement rules as task4, but NO facts here.
% the llm writes the facts + query, this file does the reasoning

:- use_module(library(lists)).
:- use_module(library(ordsets)).

% llm program fills these in (dynamic so missing ones just fail)
:- dynamic passage/3, slide/2, item_in/2, starts_with/1, counters/2.

% --- rules from task4 ---

connected(A, B, H) :- passage(A, B, H).
connected(A, B, H) :- passage(B, A, H).
connected(A, B, none) :- slide(A, B).

collect(Room, Inv0, Inv) :-
    findall(I, item_in(Room, I), Found),
    list_to_ord_set(Found, New),
    ord_union(Inv0, New, Inv).

survives(none, _).
survives(H, Inv) :-
    counters(H, Item),
    ord_memberchk(Item, Inv).

step(Room-Inv0, Next-Inv) :-
    connected(Room, Next, H),
    survives(H, Inv0),
    collect(Next, Inv0, Inv).

walk(Goal-Inv, Goal, [], Inv).
walk(State, Goal, [Next|Rest], Inv) :-
    step(State, Next-Inv1),
    walk(Next-Inv1, Goal, Rest, Inv).

route(Start, Goal, Inv0, Need, Inv, [Start|Rooms]) :-
    list_to_ord_set(Inv0, S0),
    collect(Start, S0, S1),
    list_to_ord_set(Need, NeedSet),
    between(0, 20, N),
    length(Rooms, N),
    walk(Start-S1, Goal, Rooms, Inv),
    ord_subset(NeedSet, Inv).

blocked_by(From, To, Hazard, Item) :-
    connected(From, To, Hazard),
    Hazard \== none,
    counters(Hazard, Item).

unbeatable(Hazard) :-
    counters(Hazard, Item),
    \+ starts_with(Item),
    \+ item_in(_, Item).

% --- short names the llm is allowed to use in queries ---
% they check args so the llm gets an error it can actually fix

start_items(Items) :- findall(I, starts_with(I), Items).

items_list(Pred, Items) :-
    (   is_list(Items) -> true
    ;   throw(error(type_error(list, Items),
                    context(Pred, 'the items argument must be a list like [sandbag]')))
    ).

can_reach(From, To) :-
    start_items(S),
    once(route(From, To, S, [], _, _)).

can_reach_holding(From, To, Need) :-
    items_list(can_reach_holding/3, Need),
    start_items(S),
    once(route(From, To, S, Need, _, _)).

% "what if he started with different stuff"
can_reach_starting_with(Items, From, To) :-
    items_list(can_reach_starting_with/3, Items),
    once(route(From, To, Items, [], _, _)).

shortest_moves(From, To, N) :-
    start_items(S),
    once(route(From, To, S, [], _, Path)),
    length(Path, Len),
    N is Len - 1.
