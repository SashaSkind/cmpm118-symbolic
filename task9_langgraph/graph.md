# the graph

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	retrieve(retrieve)
	grade(grade)
	formulate(formulate)
	solve(solve)
	retrieve_missing(retrieve_missing)
	check_meaning(check_meaning)
	__end__([<p>__end__</p>]):::last
	__start__ --> retrieve;
	check_meaning -.-> __end__;
	check_meaning -.-> formulate;
	formulate --> solve;
	grade -.-> formulate;
	grade -.-> retrieve;
	retrieve --> grade;
	retrieve_missing --> retrieve;
	solve -.-> __end__;
	solve -.-> check_meaning;
	solve -.-> formulate;
	solve -.-> retrieve_missing;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
