(* my rocq proofs. run: rocq compile my_proofs.v *)

(* prereqs *)
Fixpoint add (n m : nat) : nat :=
  match n with
  | O => m
  | S n' => S (add n' m)
  end.

(* proof *)
Theorem add_succ_r : forall n m, add n (S m) = S (add n m).
Proof.
  intros n m. induction n as [| n' IH].
  -
    simpl. reflexivity.
  -
    simpl.
    rewrite IH.
    reflexivity.
Qed.


(* ===== temple ===== *)


(* types *)
Inductive room : Type :=
  | entrance | hall_of_echoes | snake_pit | flooded_cellar | spider_tunnel
  | crypt | chasm_ledge | sun_gate | idol_chamber | boulder_run | waterfall_exit.

Inductive item : Type := whip | torch | sandbag | sun_amulet | shield.

Inductive hazard : Type :=
  | none | snakes | spiders | darkness | chasm | sealed_door | poison_darts.

(* facts *)
Inductive passage : room -> room -> hazard -> Prop :=
  | p_hall    : passage entrance hall_of_echoes none
  | p_snakes  : passage hall_of_echoes snake_pit snakes
  | p_cellar  : passage snake_pit flooded_cellar none
  | p_spiders : passage hall_of_echoes spider_tunnel spiders
  | p_crypt   : passage spider_tunnel crypt darkness
  | p_ledge   : passage crypt chasm_ledge none
  | p_chasm   : passage chasm_ledge sun_gate chasm
  | p_door    : passage sun_gate idol_chamber sealed_door
  | p_darts   : passage hall_of_echoes idol_chamber poison_darts
  | p_exit    : passage boulder_run waterfall_exit none.

Inductive slide : room -> room -> Prop :=
  | s_idol : slide idol_chamber boulder_run.

Inductive item_in : room -> item -> Prop :=
  | i_torch   : item_in hall_of_echoes torch
  | i_sandbag : item_in flooded_cellar sandbag
  | i_amulet  : item_in crypt sun_amulet.

Inductive starts_with : item -> Prop :=
  | sw_whip : starts_with whip.

Inductive counters : hazard -> item -> Prop :=
  | k_snakes   : counters snakes torch
  | k_spiders  : counters spiders torch
  | k_darkness : counters darkness torch
  | k_chasm    : counters chasm whip
  | k_door     : counters sealed_door sun_amulet
  | k_darts    : counters poison_darts shield.

(* rules *)
Inductive connected : room -> room -> hazard -> Prop :=
  | conn_fwd   : forall a b h, passage a b h -> connected a b h
  | conn_back  : forall a b h, passage b a h -> connected a b h
  | conn_slide : forall a b, slide a b -> connected a b none.

Inductive visit : room -> Prop :=
  | v_start  : visit entrance
  | v_free   : forall a b, connected a b none -> visit a -> visit b
  | v_hazard : forall a b h i,
      connected a b h -> counters h i -> has i -> visit a -> visit b
with has : item -> Prop :=
  | h_start : forall i, starts_with i -> has i
  | h_found : forall r i, item_in r i -> visit r -> has i.

(* prereq lemmas *)
Lemma visit_hall : visit hall_of_echoes.
Proof.
  apply v_free with (a := entrance).
  - apply conn_fwd. apply p_hall.
  - apply v_start.
Qed.

Lemma has_torch : has torch.
Proof.
  apply h_found with (r := hall_of_echoes).
  - apply i_torch.
  - apply visit_hall.
Qed.

Lemma visit_spider_tunnel : visit spider_tunnel.
Proof.
  apply v_hazard with (a := hall_of_echoes) (h := spiders) (i := torch).
  - apply conn_fwd. apply p_spiders.
  - apply k_spiders.
  - apply has_torch.
  - apply visit_hall.
Qed.

(* proofs *)
Lemma visit_crypt : visit crypt.
Proof.
  apply v_hazard with (a := spider_tunnel) (h := darkness) (i := torch).
  - apply conn_fwd. apply p_crypt.
  - apply k_darkness.
  - apply has_torch.
  - apply visit_spider_tunnel.
Qed.

Lemma has_sun_amulet : has sun_amulet.
Proof.
  apply h_found with (r := crypt).
  apply i_amulet.
  apply visit_crypt.
Qed.

Lemma visit_snake_pit : visit snake_pit.
Proof.
  apply v_hazard with (a := hall_of_echoes) (h := snakes) (i := torch).
  - apply conn_fwd. apply p_snakes.
  - apply k_snakes.
  - apply has_torch.
  - apply visit_hall.
Qed.

Lemma visit_flooded_cellar : visit flooded_cellar.
Proof.
  apply v_free with (a := snake_pit).
  - apply conn_fwd. apply p_cellar.
  - apply visit_snake_pit.
Qed.

Lemma has_sandbag : has sandbag.
Proof.
  apply h_found with (r := flooded_cellar).
  apply i_sandbag.
  apply visit_flooded_cellar.
Qed.

(* proofs that  impossible *)
Theorem whip_not_in_rooms : forall r, ~ item_in r whip.
Proof.
  intros r H. inversion H.
Qed.

Print Assumptions add_succ_r.
Print Assumptions has_sandbag.
Print Assumptions has_sun_amulet.
Print Assumptions whip_not_in_rooms.
