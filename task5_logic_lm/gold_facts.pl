% answer key: the task4 temple facts (correct translation of the story)

passage(entrance,      hall_of_echoes, none).
passage(hall_of_echoes, snake_pit,     snakes).
passage(snake_pit,     flooded_cellar, none).
passage(hall_of_echoes, spider_tunnel, spiders).
passage(spider_tunnel, crypt,          darkness).
passage(crypt,         chasm_ledge,    none).
passage(chasm_ledge,   sun_gate,       chasm).
passage(sun_gate,      idol_chamber,   sealed_door).
passage(hall_of_echoes, idol_chamber,  poison_darts).
passage(boulder_run,   waterfall_exit, none).

slide(idol_chamber, boulder_run).

item_in(hall_of_echoes, torch).
item_in(flooded_cellar, sandbag).
item_in(crypt,          sun_amulet).

starts_with(whip).

counters(snakes,       torch).
counters(spiders,      torch).
counters(darkness,     torch).
counters(chasm,        whip).
counters(sealed_door,  sun_amulet).
counters(poison_darts, shield).
