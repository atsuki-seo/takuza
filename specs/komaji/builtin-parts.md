# Built-in parts

Draft 0.3. This file is reference for [SPEC.md](SPEC.md). It lists the layout containers ([section 15.3](SPEC.md#153-layout)), the built-in parts, and the look templates ([section 15.4](SPEC.md#154-looks)). For each part it gives the props, the elements the part displays, the gestures it supports, its default gesture in the generated UI ([section 15.9](SPEC.md#159-generated-ui)), how it shows hidden pieces, and how it highlights and animates. Custom parts are in [section 16](SPEC.md#16-custom-parts) and [parts-api.d.ts](parts-api.d.ts).

## Contents

1. [Conventions](#1-conventions)
2. [Layout containers](#2-layout-containers): Table, Row, Column, Stack, Free
3. [Zone parts](#3-zone-parts): Grid, HexGrid, Graph, Deck, Pile, Hand, Row, Card
4. [Value and status parts](#4-value-and-status-parts): Counter, Text, Track, Die, Timer, PlayerArea, Log
5. [Decision parts](#5-decision-parts): Button, ActionBar, Prompt
6. [Look templates](#6-look-templates): CardFace, CardBack, Token, Meeple, Tile
7. [Custom parts as look templates](#7-custom-parts-as-look-templates)
8. [Summary](#8-summary)
9. [Arguments used by the examples](#9-arguments-used-by-the-examples)

## 1. Conventions

### 1.1 Arguments

A part call is `Name(positional, name: expr, ...)`. A part takes at most one positional argument, and it comes first. Every other argument is a named prop. A look may write the same props as a block of `name: expr` lines ([section 15.4](SPEC.md#154-looks)).

The client evaluates every argument against the projection of `me` ([section 15.2](SPEC.md#152-view-scope)). A prop without a default in its table is required. A prop whose value is `none` acts as if it were left out.

A prop name is never read as a bare name in an expression, so it may be any word, including a keyword of [section 3.5](SPEC.md#35-keywords). The text on a card is `title`. No built-in prop is named after a built-in name such as `count`, `min`, or `max`.

### 1.2 Prop types

| Type | Values |
| --- | --- |
| `int` | Any `int` expression, including range types. |
| `bool` | `true` or `false`. |
| `string` | A string literal, with `{expr}` interpolation ([section 3.6](SPEC.md#36-literals)). Asset paths use it, such as `"art/gem_{.color}.png"`. An enum value interpolates as its member name, an integer in decimal, and `none` as nothing. An asset path is relative to the root of the game package. |
| `text` | Text that a player reads: a plain string or a localized text literal ([section 3.7](SPEC.md#37-labels-and-localized-text)). An enum value interpolates as its label in the player's language. |
| `display` | A value shown as text: a `text`, an `int`, or an enum value, or an optional of one of them. An enum value shows as its label in the player's language. `none` shows nothing, and the prop's default does not apply. |
| `color` | A seat color such as `p.color`, a theme color name, or a string `"#rrggbb"` ([section 15.2](SPEC.md#152-view-scope)). The theme color names are `"text"`, `"muted"`, `"surface"`, `"accent"`, `"success"`, `"warning"`, and `"danger"`. The client theme sets their values, so they follow light and dark modes. |
| `Player` | A player. |
| `T?` | A piece of component `T`, or `none`. |
| zone | A zone reference ([section 4.8](SPEC.md#48-zones-as-collections)), such as `market` or `p.hand`. Each part names the zone kinds it accepts. A container zone is a `stack`, `set`, or `slots` zone. |

### 1.3 Elements and gestures

A gesture source names pieces or cells, and an element counts only where a part in the layout displays it ([section 15.5](SPEC.md#155-gesture-bindings)). Each zone part below says which elements it displays. Value, status, and decision parts display no elements, except that `PlayerArea` displays its player ([PlayerArea](#playerarea)). Look templates display no elements of their own, because the part around them does.

A part supports some of these gesture roles for the elements it displays:

| Role | Gesture | Meaning |
| --- | --- | --- |
| Tap | `tap x in S` | The player taps a displayed element. |
| Drag from | `drag a in S to ...` | The player picks up a displayed piece. |
| Drop on | `drag ... to b in T` | The player drops a dragged piece on a displayed element of `T`. When `T` is a container zone, such as `to order_discard`, the whole area of a part that displays that zone takes the drop, also when the zone is empty. |
| Select | `select xs in S, confirm TEXT` | The player toggles displayed elements, then presses the confirm button in the `Prompt`. |

When several `tap` bindings are live on one element, or several `drag` bindings on one piece and one drop target, the first in written order runs, and generated bindings come after written ones ([section 15.5](SPEC.md#155-gesture-bindings)). When a `tap` binding and a `select` binding share elements, a tap runs the `tap` binding. A long press, or a secondary click, starts selection mode for the `select` binding ([section 15.5](SPEC.md#155-gesture-bindings)).

The default gesture of every zone part is tap. The generated UI binds `tap` when an action's first parameter ranges over the zone or cell that the part displays. When `me` has a pending ask, a tap on a displayed option answers a `pick 1`, and a larger pick enters selection mode ([section 15.6](SPEC.md#156-highlighting-and-blocking)).

### 1.4 Hidden pieces

A part draws each piece as the projection of `me` holds it ([section 14](SPEC.md#14-visibility-and-per-player-projection)).

| The client holds | The part draws |
| --- | --- |
| The piece as an id with its fields | The piece's `look T`, or the default look. |
| The piece as a handle with its public fields | The piece's `look T back`, or the default back. A handle is still an element, so it can be live. |
| A `count_only` zone | The count only. No piece reaches the client, so the part displays no elements for that zone. |

The default look is a `Token` for a piece in a spatial zone and a `CardFace` for a piece in a container zone, with the component label as the title and the field values as text ([section 15.4](SPEC.md#154-looks)). The default back is a plain `CardBack` or a plain `Token` in the same places.

### 1.5 Highlighting

Every zone part follows [section 15.6](SPEC.md#156-highlighting-and-blocking). The view author writes no highlight code.

- While `me` is deciding, the part marks live elements and dims the rest. Live cells get an outline. Live pieces are raised.
- For `drag`, picking up a live piece marks the live drop targets for that piece. A drop anywhere else returns the piece.
- For `select`, a selected element stays raised. The part recomputes which elements are live after each toggle. The confirm button is enabled only when the selection is a legal move.
- A gesture on an element that is not live does nothing and shows a short "not allowed" cue.
- When `me` has a pending ask, the ask's options are live wherever a part displays them, without a binding.

### 1.6 Animation

Every zone part follows [section 15.8](SPEC.md#158-automatic-animation). The view author writes no animation code.

- A move event slides the piece from the part that displays its old place to the part that displays its new place.
- A piece that changes from a handle to an id flips face up. One that changes from an id to a handle flips face down.
- A `shuffled` event plays a shuffle on every part that displays the zone. The client does not pair the old and new handles.
- A `rolled` event rolls each `Die` part that has no positional value, with one die for each die of the event.
- A created piece fades in. A removed piece fades out.
- When no part displays the old or the new place of a piece, the piece slides to or from the `PlayerArea` of the zone's owner. For a global zone, or when that `PlayerArea` is not shown, the piece fades instead. A `count_only` zone animates only its count.

The client queues animations in event order. A player can speed them up or turn them off in the client settings.

## 2. Layout containers

A container arranges child nodes. A child is a part, a container, a `for each` node, or an `if` node ([section 15.3](SPEC.md#153-layout)). Containers take no props and display no elements.

### Table

The root of a table layout. It has five named slots.

| Slot | Place | Generated content ([section 15.9](SPEC.md#159-generated-ui)) |
| --- | --- | --- |
| `top` | Across the top edge | `PlayerArea` of each other player |
| `bottom` | Across the bottom edge | `PlayerArea(me)` |
| `left` | Down the left edge | None |
| `right` | Down the right edge | `Log` |
| `center` | The remaining middle space | The global zones |

Each slot holds one or more nodes. A slot that holds several nodes lays them out as a `Column`. A name that is not one of these slots is `E0901`. If the layout has no `Prompt`, the client places one above the `bottom` slot ([section 15.7](SPEC.md#157-prompts)). The action bar sits under the `Prompt` unless the layout has an `ActionBar` ([section 5](#actionbar)).

### Row

As a container, `Row:` with children lays them out left to right. `Row(zone)` with a positional argument is the zone part in [section 3](#row-1), and it takes no children.

### Column

Lays out its children top to bottom.

### Stack

Draws its children on top of one another, the last on top. A tap goes to the topmost child that has a live element under the pointer ([section 1.5](#15-highlighting)). A child without a live element there lets the tap pass to the children below it. So in a `Stack` of two `Graph` parts, the upper graph takes a tap on a node only while a binding or a pending ask is live on its element there, and the lower graph takes the tap otherwise.

### Free

Places each child at a position. Each child gives `x:` and `y:` as named arguments, in layout units, where the container is 1000 units wide. A child can also give `w:` and `h:` in the same units. Without them it takes its natural size. Every part and container accepts these four arguments when its parent is `Free`.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `x` | `int` | 0 | The left edge of the child, in layout units. Only inside `Free`. |
| `y` | `int` | 0 | The top edge of the child, in layout units. Only inside `Free`. |
| `w` | `int` | natural width | The width of the child, in layout units. Only inside `Free`. With `w` and without `h`, the child keeps its natural aspect ratio, and the same holds the other way round. |
| `h` | `int` | natural height | The height of the child, in layout units. Only inside `Free`. |

## 3. Zone parts

### Grid

Draws a `grid` zone as rows of square cells, with `(0, 0)` at the top left.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `grid` zone | | The zone to draw. |
| `background` | `string` | none | An image drawn under the cells. |
| `flip` | `bool` | `false` | Draw the zone turned by 180 degrees, so `(0, 0)` is at the bottom right. Coordinates, gestures, and looks do not change. `flip: me == players[1]` shows each of two players the board from their own side. |

- Generated for: a `grid` zone.
- Displays: every cell, and every piece on each cell. A cell that holds several pieces fans them inside the cell, bottom first.
- Gestures: tap a cell or a piece. Drag from a piece. Drop on a cell, or on a piece when `T` names pieces. Select cells or pieces.
- Default gesture: tap.
- Cells: drawn with `look Cell of Z`, or as a plain square.
- Hidden pieces: handles, such as other players' pieces on a global `owner_only` board, are drawn with their back look.
- Highlighting: live cells are outlined. Live pieces are raised.
- Animation: pieces slide into and out of cells, fade in when created, and fade out when removed.

### HexGrid

Draws a `hex` zone as hexagonal cells, with the cell `(0, 0)` at the center.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `hex` zone | | The zone to draw. |
| `orientation` | `string` | `"flat"` | `"flat"` puts a flat edge at the top of each cell. `"pointy"` puts a corner at the top. |
| `background` | `string` | none | An image drawn under the cells. |
| `flip` | `bool` | `false` | Draw the zone turned by 180 degrees around the cell `(0, 0)`, as `Grid` does. |

- Generated for: a `hex` zone.
- Corners and sides: when the zone declares them ([section 4.5](SPEC.md#45-cells)), the part draws each corner as a point and each side as a short line on the edge between two hexes, with their pieces on them. They take taps, drops, and looks as cells do.
- Displays, gestures, default gesture, cells, hidden pieces, highlighting, and animation: as `Grid`, with hexagonal cells.

### Graph

Draws a `graph` zone as one node per member of its enum, and one line per declared edge.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `graph` zone | | The zone to draw. |
| `background` | `string` | none | An image drawn under the nodes, such as a board picture. |
| `edges` | `string` | none | The name of one edge set of the zone ([section 5.3](SPEC.md#53-zones)). The part then draws only the edges of that set. Any other string is `E0201`. |
| `layout` | `string` | none | The path of a file in the game package that gives the position of each node, such as `"layouts/board.json"`. The file is a JSON object that maps every member name of the graph's enum to `{"x": X, "y": Y}` in pixels of `background`. The package check rejects a file that misses a node or names an unknown one. |

- Generated for: a `graph` zone.
- Placement: with `layout`, each node sits at the position that the file gives, so nodes can line up with `background`. Without `layout`, the nodes are placed in enum order on an automatic layout.
- Edges: each `edge A, B` of the zone ([section 5.3](SPEC.md#53-zones)) is drawn as a line between the two nodes, under the nodes and the pieces. Edges are undirected, so a line has no arrowhead. A graph without edges draws no lines. Each edge set gets its own line style, so roads and sea lanes look different. Two `Graph` parts of one zone in a `Stack`, each with its own `edges`, draw two styles the creator chooses.
- Displays, gestures, default gesture, cells, hidden pieces, highlighting, and animation: as `Grid`, with each node as a cell.

### Deck

Draws a `stack` zone as a face-down pile with its count.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `stack` zone | | The zone to draw. |

- Generated for: a `stack` zone declared `hidden`.
- Displays: the top piece only. The count of the zone is shown on the pile.
- Gestures: tap the top piece. Drag from the top piece. Drop on the deck. A `select` over the zone reaches only the top piece.
- Default gesture: tap.
- Hidden pieces: the top of a `hidden` deck is a handle, drawn with its back look. A `count_only` deck shows the count and displays no element.
- Highlighting: a live top piece is raised. A live drop area is outlined.
- Animation: a drawn piece slides from the deck to its new place. A `shuffled` event, including one raised by `refill`, plays a shuffle on the deck.

### Pile

Draws a container zone as a face-up pile with its count.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | container zone | | The zone to draw. |

- Generated for: a `stack` zone declared `public`, and every `count_only` zone.
- Displays: the last piece in zone order, which is the top of a stack. The count of the zone is shown on the pile.
- Gestures: as `Deck`.
- Default gesture: tap.
- Hidden pieces: a top piece that `me` cannot see is drawn with its back look. A `count_only` pile shows the count and displays no element.
- Highlighting: as `Deck`.
- Animation: pieces slide onto and off the pile. A `shuffled` event plays a shuffle on the pile. For a `count_only` zone, the count changes ([section 14.4](SPEC.md#144-events-and-log-in-projections)).

### Hand

Draws a container zone as a fan of cards.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | container zone | | The zone to draw. |

- Generated for: a `set` zone declared `owner_only` and owned by `me`, and a per-player `stack` or `set` zone declared `shown to`.
- Displays: every piece, in zone order, overlapping.
- Gestures: tap a piece. Drag from a piece. Drop on the hand. Select pieces.
- Default gesture: tap.
- Hidden pieces: another player's `owner_only` hand arrives as handles, so `Hand(p.hand)` shows a fan of backs. A handle stays the same while the piece stays in the hand ([section 14.3](SPEC.md#143-piece-identity-in-projections)), so the fan keeps each back in its place. A `shown to` hand arrives as handles to every player outside its set. So in Hanabi each player sees their own hand as backs with the public clue fields, and every other hand face up.
- Highlighting: live pieces are raised. Selected pieces stay raised further.
- Animation: a piece drawn from a hidden deck into `me`'s hand arrives as a handle leaving the deck and an id entering the hand, so it flips face up as it slides in.

### Row

`Row(zone)` draws a container zone as a line of pieces. `Row:` with children is the container in [section 2](#row).

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | container zone | | The zone to draw. |
| `show_empty` | `bool` | `false` | For a `slots` zone, draw each empty slot as an outline, so slot positions stay fixed. Other zone kinds ignore it. |
| `group_by` | `int`, `bool`, or enum, per piece | none | A key for each piece, where `.field` and `it` read the piece, as in a look ([section 6](#6-look-templates)). Pieces with equal keys sit together as one group, with a gap between groups. It may read only public fields, as a `back` look, so handles are grouped too (`E0201`). |

- Generated for: a `set` or `slots` zone visible to `me`.
- Displays: every piece, in zone order, side by side. With `group_by`, the groups follow the zone order of their first pieces, and the pieces of a group keep their zone order. An empty slot is drawn but is not an element, because a slot is neither a piece nor a cell.
- Gestures: tap a piece. Drag from a piece. Drop on the row. Select pieces.
- Default gesture: tap.
- Hidden pieces: handles are drawn with their back look. A `count_only` row shows the count and displays no element.
- Highlighting: live pieces are raised.
- Animation: pieces slide into and out of the row.

### Card

Draws one piece.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `T?` | | The piece to draw. `none` draws an empty outline. |

- Generated for: nothing.
- Displays: the piece.
- Gestures: tap the piece. Drag from the piece. Drop on the piece. Select the piece.
- Default gesture: tap.
- Hidden pieces: a piece that `me` cannot see is drawn with its back look.
- Highlighting: a live piece is raised.
- Animation: `Card` shows a value, not a place, so it redraws when the value changes and takes no part in slide animations.

## 4. Value and status parts

These parts display no elements and support no gestures. `PlayerArea` is the exception: it displays its player for the options of an ask.

### Counter

Shows an integer.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `int` | | The value to show. |
| `title` | `text` | none | A caption next to the value. |

- Generated for: an `int` variable.
- Animation: none. Variable changes raise no events ([section 10.1](SPEC.md#101-events)).

### Text

Shows a value as text.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `display` | | The value to show, such as an enum value or a text with interpolation. `none` shows nothing ([section 1.2](#12-prop-types)). |
| `color` | `color` | `"text"` | The color of the text. |

- Generated for: a variable that is not an `int` ([section 15.9](SPEC.md#159-generated-ui)).
- Animation: none, as `Counter`.

### Track

Shows an integer as a marker on a numbered track.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `int` | | The value to mark. |
| `length` | `int` | | The number of spaces on the track. |
| `start` | `int` | 0 | The number of the first space. |
| `title` | `text` | none | A caption next to the track. |
| `color` | `color` | neutral | The color of the marker. |

- Generated for: nothing.
- Animation: none, as `Counter`.

### Die

Shows a die.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `int` | none | The value to show. Without it, the part draws each die of the latest `rolled` event in the projection of `me`, one die per value, in the order of the roll. So `Die()` after `roll 2d6` draws two dice. Before the first roll, it draws one blank die. |
| `sides` | `int` | 6 | The number of sides. |

- Generated for: nothing.
- Animation: a `Die` without a positional value rolls each of its dice on each `rolled` event, and each die lands on its own value.

### Timer

Shows the clock of a decision.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `remaining_ms` | `int` | `timer.remaining_ms` | The time left, in milliseconds. |
| `total_ms` | `int` | `timer.total_ms` | The full time, in milliseconds. When it is 0, the timer shows nothing. |

- Generated for: nothing.
- Animation: the timer redraws whenever a prop value changes.

### PlayerArea

Groups what belongs to one player under a header.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `Player` | | The player. |
| `compact` | `bool` | `false` | Draw the header on one line and the children at a smaller size, for narrow screens. |

- Generated for: each player, from the per-player zones and variables.
- Header: `p.name` in `p.color`, a turn marker while `current == p`, a waiting marker while the engine waits for `p` ([section 14.5](SPEC.md#145-decisions-in-projections)), and an offline marker while `p.connected` is false.
- Children: `PlayerArea(p):` with children draws those children below the header. `PlayerArea(p)` without children draws the generated parts for `p`'s per-player zones and variables: a `Counter` for each `int` variable and a text line for any other variable ([section 15.9](SPEC.md#159-generated-ui)). So `PlayerArea(me)` in `harvest_hall.kmj` displays `me.pool` in a generated `Row`, which is the source of its `drag` binding.
- Displays: its player, as an element. While `me` has a pending ask over players, each shown `PlayerArea` of an option is live, and a tap on its header answers a `pick 1` or toggles the player in a larger pick ([section 15.6](SPEC.md#156-highlighting-and-blocking)). The `Prompt` shows as buttons only the options without a shown `PlayerArea`. A gesture binding cannot name a player, because a source names pieces or cells ([section 15.5](SPEC.md#155-gesture-bindings)).
- Spectators: `PlayerArea(me)` reads `me`, so a spectator does not see it ([section 15.2](SPEC.md#152-view-scope)).

`PlayerArea` is the only part that takes children.

### Log

Shows the log of the match.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| None | | | `Log()` takes no arguments. |

- Generated for: the `right` slot of the generated `Table`.
- Content: the log built from projected events, so each player sees only what that player could see ([section 14.4](SPEC.md#144-events-and-log-in-projections)). It includes the reveal of each simultaneous submission and each void submission ([section 12.6](SPEC.md#126-simultaneous-resolution)), each ask the engine answered because only one answer was possible ([section 7.1](SPEC.md#71-ask)), and each move a timeout chose, with its mark ([section 12.9](SPEC.md#129-timeouts)).

## 5. Decision parts

### Button

Draws one button.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| positional | `text` | | The text on the button. |

- Use: the client draws a `Button` in the action bar ([ActionBar](#actionbar)) for each `button` binding and for each generated button ([section 15.9](SPEC.md#159-generated-ui)). A generated button shows the action label.
- Highlighting: the button is enabled while the move its binding produces is legal, and dimmed otherwise.
- In a layout: this draft has no syntax that connects a `Button` node in a layout to an action, so layouts do not name `Button`.

### ActionBar

Shows the buttons of the decision `me` is making.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| None | | | `ActionBar()` takes no arguments. |

- Generated for: nothing. When the layout has no `ActionBar`, the client puts the action bar under the `Prompt` ([section 15.5](SPEC.md#155-gesture-bindings)).
- Content: a `Button` for each `button` binding and for each generated button ([Button](#button)). The confirm and cancel buttons of a selection or of a prompt belong to the `Prompt`, not to the action bar.
- Placement: the layout puts `ActionBar()` where the buttons should appear. The `Prompt` is placed on its own ([Prompt](#prompt)).

### Prompt

Shows the decision `me` is making ([section 15.7](SPEC.md#157-prompts)).

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| None | | | `Prompt()` takes no arguments. |

- Text: the first match of `prompt for ACTION.ASK`, `prompt for ACTION`, the `label` in `rules`, and the name derived from the identifier.
- Options: the options of a pending ask that no part displays, such as enum members, numbers, and players without a shown `PlayerArea`, appear as buttons.
- Slider: when the domain of a parameter the client prompts is an integer range `a..b`, or an ask picks one integer from such a range, the `Prompt` draws a slider and a confirm button instead of one button per value. The slider runs from the least to the greatest legal value and stops only on legal values. The confirm button sends the chosen value.
- Buttons: the confirm button of a `select` binding, with its `TEXT`, and of a larger pick or an ordering ([section 15.6](SPEC.md#156-highlighting-and-blocking)). A cancel button while the client completes an action's arguments.
- Draft sheet: in a simultaneous node with `per`, the `Prompt` lists each element with its draft order, which starts at the timeout order. The player selects an element there for a binding that leaves out the first argument. A confirm button submits the whole sheet ([section 15.5](SPEC.md#155-gesture-bindings)).
- During an `ask each`: each asked player sees their own options until they answer, and then their answer and the players the engine still waits for. The `Prompt` of every viewer marks who has answered ([section 7.2](SPEC.md#72-asks-to-several-players)).
- While another player decides: the players the engine is waiting for, such as "waiting for Alice". Other players never see the ask name or its options, nor an answer to an `ask each` before it closes ([section 14.5](SPEC.md#145-decisions-in-projections)).
- Placement: if the layout has no `Prompt`, the client places one above the `bottom` slot when the root is a `Table`, and at the end of the root container otherwise. The action bar sits under the `Prompt`, unless the layout has an `ActionBar` ([ActionBar](#actionbar)).

## 6. Look templates

A look template draws one piece or one cell. A `look` names it with props ([section 15.4](SPEC.md#154-looks)). In those props, `.field` and `it` read the piece or cell ([section 6.3](SPEC.md#63-implicit-subject)). In a `back` look, the props may read only public fields.

The zone part around a template decides the size, the placement, the gestures, the highlighting, and the animation. A template has no events.

| Template | `look T` | `look T back` | `look Cell of Z`, `Corner of Z`, `Side of Z` | Also a layout part |
| --- | --- | --- | --- | --- |
| `CardFace` | yes | yes | no | no |
| `CardBack` | yes | yes | no | no |
| `Token` | yes | yes | no | yes |
| `Meeple` | yes | yes | no | yes |
| `Tile` | yes | yes | yes | no |
| A custom part | yes | yes | yes | yes |

`Token` and `Meeple` double as layout parts. In a layout they draw a fixed shape and display no element, as `Token(shape: "seal")` does in `sealed_bids.kmj`. `Card` is a layout part and not a template, because it draws a piece through that piece's look.

### CardFace

The face of a card.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `title` | `display` | The component label | The main text, along the bottom of the card. |
| `corner` | `display` | none | A small value in the top-left corner, such as a cost or a suit. |
| `badge` | `display` | none | A value in a circle at the top right, such as points. |
| `image` | `string` | none | An image that fills the card. |

### CardBack

The back of a card.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `image` | `string` | none | An image that fills the card. Without it, a plain back. |
| `title` | `display` | none | Text on the back. In a `back` look it may read only public fields (`E0201`). |

### Token

A flat game piece.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `shape` | `string` | `"circle"` | One of `"circle"`, `"square"`, `"hex"`, `"ring"`, `"cross"`, `"seal"`. |
| `color` | `color` | neutral | The fill color. |
| `title` | `display` | none | Text on the token. |

### Meeple

A standing figure for a worker.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `color` | `color` | neutral | The fill color. |

### Tile

A square image, usually the ground of a cell.

| Prop | Type | Default | Meaning |
| --- | --- | --- | --- |
| `image` | `string` | | The image to draw. |

In `look Cell of Z as Tile(...)`, the tile fills the cell, and the pieces on the cell are drawn over it.

## 7. Custom parts as look templates

A `look` may name a custom part instead of a built-in template ([section 15.4](SPEC.md#154-looks)). The look passes the piece or cell to the part as a prop, through the implicit subject.

```
part GemCard from "parts/gem-card.ts":
  props:
    gem: Gem
    glow: bool
  fallback: CardFace(title: gem.color, corner: gem.cost)

view:
  look Gem as GemCard(gem: it, glow: .points == 3)
  look Gem back as GemCard(gem: it, glow: false)
```

- The prop has the component type, here `gem: Gem`. The part receives a piece reference ([section 16.1](SPEC.md#161-declaration)). In `look T`, the reference holds the id and the fields. In `look T back`, it is a handle with the public fields only, so the back look cannot pass hidden information.
- For `look Cell of Z`, the prop has type `Cell of Z` or `Cell`, and the look passes `it`. The part receives a cell reference with the cell's coordinates and its cell fields. The look passes any other value the part needs, such as `.top`, as its own prop.
- Every prop is evaluated against the projection of `me` ([section 16.3](SPEC.md#163-props)), as in any look.
- A look has no `as NAME`, so no `on inst.event` binding can name a look instance. Its `host.emit` calls resolve to `rejected`, and its legal targets are empty.
- A custom part used as a look gets no pointer input. The zone part around it handles the gestures, the highlighting, and the animation.
- A view shows at most 64 custom look instances at once ([section 18](SPEC.md#18-limits)). A piece or cell beyond that limit uses the fallback of its part.
- A prop can have the view type `text` or `color` ([section 15.2](SPEC.md#152-view-scope)). The part receives a `text` prop as a string in the player's language.
- The fallback ([section 16.7](SPEC.md#167-fallback)) should be a look template, so that the piece or cell still draws when the part cannot run.

## 8. Summary

| Part | Positional | Generated for | Displays | Tap | Drag from | Drop on | Select |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `Grid` | `grid` zone | `grid` zone | cells, pieces | yes | pieces | cells, pieces | yes |
| `HexGrid` | `hex` zone | `hex` zone | cells, corners, sides, pieces | yes | pieces | cells, corners, sides, pieces | yes |
| `Graph` | `graph` zone | `graph` zone | cells, pieces | yes | pieces | cells, pieces | yes |
| `Deck` | `stack` zone | `hidden` stack | top piece | yes | top piece | the deck | top piece |
| `Pile` | container zone | `public` stack, `count_only` zone | top piece | yes | top piece | the pile | top piece |
| `Hand` | container zone | `owner_only` set of `me`, per-player `shown to` zone | pieces | yes | pieces | the hand | yes |
| `Row` | container zone | `set` or `slots` visible to `me` | pieces | yes | pieces | the row | yes |
| `Card` | `T?` | | the piece | yes | the piece | the piece | yes |
| `Counter` | `int` | `int` variable | | | | | |
| `Text` | `display` | variable that is not an `int` | | | | | |
| `Track` | `int` | | | | | | |
| `Die` | `int`, optional | | | | | | |
| `Timer` | | | | | | | |
| `PlayerArea` | `Player` | each player | its player, and through children | ask options | | | ask options |
| `Log` | | `right` slot | | | | | |
| `Button` | `text` | `button` bindings, parameterless actions | | | | | |
| `ActionBar` | | | | | | | |
| `Prompt` | | above `bottom` when missing | ask options as buttons, an integer range as a slider | | | | |
| `Token`, `Meeple` | | default look in spatial zones (`Token`) | | | | | |

## 9. Arguments used by the examples

Every part call in [examples/](../../examples/), with the section that defines its arguments.

| Call | File | Defined in |
| --- | --- | --- |
| `Row(p.vault)`, `Row(me.vault)`, `Row(p.played)`, `Row(me.played)`, `Row(p.won)`, `Row(me.won)` | gem_market, lead_and_follow, sealed_bids | [Row](#row-1) |
| `Row(market, show_empty: true)` | gem_market | [Row](#row-1) |
| `Hand(p.hand)`, `Hand(me.hand)` | gem_market, lead_and_follow | [Hand](#hand) |
| `Deck(gem_deck)`, `Deck(order_deck)`, `Deck(deck)`, `Deck(treasure_deck)` | gem_market, lead_and_follow, sealed_bids | [Deck](#deck) |
| `Pile(order_discard)`, `Pile(lot)`, `Pile(lost)` | gem_market, sealed_bids | [Pile](#pile) |
| `Counter(p.coins, title: ...)`, `Counter(p.tricks, title: ...)`, `Counter(p.bid, title: ...)`, `Counter(territory(p), title: ...)`, `Counter(p.coins)`, `Counter(coins)` | gem_market, lead_and_follow, sealed_bids, honeycomb | [Counter](#counter) |
| `Timer(remaining_ms: ..., total_ms: ...)` | sealed_bids, as a fallback | [Timer](#timer) |
| `PlayerArea(p)`, `PlayerArea(me)`, `PlayerArea(p, compact: true)`, with and without children | all with a layout | [PlayerArea](#playerarea) |
| `Log()` | gem_market, sealed_bids | [Log](#log) |
| `Graph(board, background: "art/board.png")` | harvest_hall | [Graph](#graph) |
| `HexGrid(board, orientation: "pointy")` | honeycomb | [HexGrid](#hexgrid) |
| `Token(shape: "seal")` in a layout | sealed_bids | [Token](#token) |
| `Token(shape: ..., color: .owner.color)`, `Token(color: .owner.color, shape: "hex")` | tic_tac_toe, honeycomb | [Token](#token) |
| `Meeple(color: .owner.color)` | harvest_hall | [Meeple](#meeple) |
| `Tile(image: ...)` | harvest_hall, honeycomb | [Tile](#tile) |
| `CardFace(title: ..., corner: ..., badge: ..., image: ...)`, `CardFace(title: ..., image: ...)`, `CardFace(title: ..., corner: ..., image: ...)` | gem_market, lead_and_follow, sealed_bids | [CardFace](#cardface) |
| `CardBack(image: ...)` | gem_market, lead_and_follow, sealed_bids | [CardBack](#cardback) |
| `CardBack(title: .value)`, the broken variant in SPEC section 17 | lead_and_follow | [CardBack](#cardback) |
| `Table` with `top`, `center`, `bottom`, `right`; `Row:`; `Column:` | all with a layout | [Layout containers](#2-layout-containers) |
