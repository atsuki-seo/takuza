/**
 * Komaji custom part API, draft 0.3. Reference for SPEC.md section 16.
 *
 * A custom part is a module whose default export implements {@link PartModule}.
 * The client runs each instance in a sandboxed frame (section 16.6). The frame
 * reaches the game only through {@link Host}: its props are a projection of `me`
 * (section 16.3), and its legal targets are a slice of the move tree of `me`
 * (section 16.5). Nothing in this API can read hidden information.
 *
 * A part that a `look` uses (section 15.4) gets no pointer input, so it never
 * emits an event, and its legal targets are empty. A view runs at most 64 such
 * instances at once. Pieces beyond the limit use the fallback of the part
 * (section 18).
 *
 * The platform generates the `Props` and `Events` types of each part from its
 * `part` declaration. See {@link GeneratedExamples}.
 */

/// <reference lib="es2020" />
/// <reference lib="dom" />

declare const brand: unique symbol;

/** A primitive with a compile-time tag, so that different ids do not mix. */
export type Brand<T, B extends string> = T & { readonly [brand]: B };

/**
 * How Komaji types reach a part. Every value is plain data, copied by
 * structured clone.
 *
 * | Komaji | TypeScript |
 * | --- | --- |
 * | `int`, `a..b`, `strict a..b` | `number` (an integer) |
 * | `bool` | `boolean` |
 * | `text` | `string`, in the player's language, resolved by the host |
 * | `color` | {@link CssColor} |
 * | enum `E` | the member name, as a string literal union |
 * | `Player` | {@link PlayerRef} |
 * | `Cell`, `Cell of Z`, `Corner of Z`, `Side of Z` | {@link CellRef} |
 * | component `T` | {@link PieceRef} |
 * | `T?` | `T \| null` |
 * | `list of T`, `set of T` | `readonly T[]`, a set in iteration order |
 * | `map K to V` | {@link MapEntries}, in key order |
 */
export type Value =
  | number
  | boolean
  | string
  | null
  | PlayerRef
  | CellRef
  | VisiblePiece
  | HiddenPiece
  | OpaquePiece
  | readonly Value[]
  | readonly (readonly [key: Value, value: Value])[];

/**
 * A `color` value, resolved by the host: a seat color, a theme color name, or
 * a `"#rrggbb"` string (section 15.2) arrives as a CSS color string.
 */
export type CssColor = string;

/** A `map K to V`, as its entries in key order. */
export type MapEntries<K, V> = readonly (readonly [key: K, value: V])[];

/** A seat at the table, with the view-only members a part may draw. */
export interface PlayerRef {
  readonly kind: "player";
  /** `p.seat`, from 0. */
  readonly seat: number;
  /** `p.name`. */
  readonly name: string;
  /** `p.color`, as a CSS color. */
  readonly color: string;
}

/**
 * The engine id of a piece that `me` can see (section 14.3). It is the integer
 * that the engine assigns, as in ir-schema.md section 14.1.
 */
export type PieceId = Brand<number, "PieceId">;

/** An opaque handle for a piece that `me` cannot see, made for `me` only (section 14.3). */
export type HandleId = Brand<string, "HandleId">;

/**
 * An opaque token for a piece that a variable or a field holds and that `me`
 * cannot see (section 14.3). It never equals a {@link HandleId}.
 */
export type TokenId = Brand<string, "TokenId">;

/** A piece that `me` can see: its id and every field `me` can see. */
export interface VisiblePiece<C extends string = string, F extends object = FieldValues> {
  readonly kind: "piece";
  readonly id: PieceId;
  /** The component name, such as `"Gem"`. */
  readonly component: C;
  readonly fields: Readonly<F>;
}

/**
 * A piece that `me` cannot see: a handle and its public fields only. The
 * handle changes when the piece enters a container hidden from `me`, when its
 * zone is shuffled, and when a reveal to `me` ends.
 */
export interface HiddenPiece<C extends string = string, P extends object = FieldValues> {
  readonly kind: "handle";
  readonly handle: HandleId;
  readonly component: C;
  readonly fields: Readonly<P>;
}

/**
 * A piece that a variable or a field holds and that `me` cannot see, or a
 * piece in a `count_only` zone, or a removed piece. It carries no component and
 * no field. The engine rejects a move that names a piece by a token.
 */
export interface OpaquePiece {
  readonly kind: "token";
  readonly token: TokenId;
}

/** A piece reference. `F` holds every field, `P` the public fields only. */
export type PieceRef<
  C extends string = string,
  F extends object = FieldValues,
  P extends object = FieldValues,
> = VisiblePiece<C, F> | HiddenPiece<C, P> | OpaquePiece;

/** Field values of a piece or a cell, by field name. */
export interface FieldValues {
  readonly [field: string]: Value;
}

/** A zone reference. `owner` is the seat of the owner of a per-player zone. */
export interface ZoneRef {
  readonly name: string;
  readonly owner: number | null;
}

/** Where a cell is in its zone (section 4.5). */
export type CellPosition =
  | { readonly kind: "grid"; readonly x: number; readonly y: number }
  | { readonly kind: "hex"; readonly q: number; readonly r: number }
  | { readonly kind: "graph"; readonly node: string }
  /** A corner or a side of a hex zone: its index among the corners or sides of the first hex cell that has it (SEMANTICS.md section 1.4). */
  | { readonly kind: "corner" | "side"; readonly q: number; readonly r: number; readonly index: number };

/** A cell of a spatial zone, with its cell fields. */
export interface CellRef<F extends object = FieldValues> {
  readonly kind: "cell";
  readonly zone: ZoneRef;
  readonly at: CellPosition;
  readonly fields: Readonly<F>;
}

/**
 * Localized text (section 3.7): a plain string, or entries of a language code
 * and a string, in source order. A part never receives a prop of this shape.
 * A `text` prop reaches the part already resolved to a string, so it needs no
 * call to {@link Host.text}. The shape appears in `enumLabels` of the `mount`
 * message.
 */
export type Text = string | { readonly [language: string]: string };

/** One event parameter, from `events:` in the part declaration. */
export interface Param<N extends string = string, T = Value> {
  readonly name: N;
  readonly type: T;
}

/** The parameters of one event, in declaration order. */
export type EventSpec = readonly Param[];

/** The shape of a generated `Events` type: event name to parameters. */
export type EventsShape<E> = { readonly [K in keyof E]: EventSpec };

/** The `Events` type of a part without `events:`. */
export type NoEvents = Record<never, never>;

/** The event names of `E`. */
export type EventName<E> = keyof E & string;

/** The complete arguments of an event, by parameter name. */
export type ArgsOf<S extends EventSpec> = {
  readonly [P in S[number] as P["name"]]: P["type"];
};

/** Each way to give a prefix of the parameters, with the type of the next one. */
type Steps<S extends EventSpec, Given extends string = never, GivenArgs = {}> =
  S extends readonly [infer H extends Param, ...infer R extends EventSpec]
    ? | { readonly given: Given; readonly args: GivenArgs; readonly next: H["type"] }
      | Steps<R, Given | H["name"], GivenArgs & { readonly [K in H["name"]]: H["type"] }>
    : never;

/** A valid `partial` for {@link Host.legalTargets}: the first parameters, none to all but one, in order. */
export type PartialArgs<S extends EventSpec> = Steps<S>["args"];

/** The type of the parameter after the ones in `Q`. */
export type NextParam<S extends EventSpec, Q> =
  Steps<S> extends infer St
    ? St extends { readonly given: infer G; readonly next: infer T }
      ? [keyof Q] extends [G]
        ? [G] extends [keyof Q]
          ? T
          : never
        : never
      : never
    : never;

/** The engine's answer to an emitted event (section 16.4). */
export type EmitResult = "accepted" | "rejected";

/** Stops a subscription. */
export type Unsubscribe = () => void;

/** The space given to the instance, in CSS pixels. */
export interface Size {
  readonly width: number;
  readonly height: number;
}

/** Client settings a part may follow. Fixed for the life of the instance. */
export interface Environment {
  /** The player's language, as a BCP 47 tag such as `"ja"`. */
  readonly locale: string;
  /** True when the player sped up or turned off animations (section 15.8). */
  readonly reducedMotion: boolean;
  readonly theme: "light" | "dark";
  readonly pixelRatio: number;
}

/** The object passed to {@link PartModule.mount}. */
export interface Host<E extends EventsShape<E> = NoEvents> {
  /**
   * Emits `event`. The client finds the `on inst.event(...)` binding, builds
   * the move, and sends it to the engine. Resolves to `"rejected"` when the
   * move is not legal, or when no binding names this instance, as for a look.
   * In a simultaneous node with `per`, the move is one order. The client puts
   * it in the draft sheet in place of the element's draft order and sends
   * nothing until the player confirms the sheet (section 15.5).
   */
  emit<K extends EventName<E>>(event: K, args: ArgsOf<E[K]>): Promise<EmitResult>;

  /**
   * Every legal value of the parameter after `partial`, given the values in
   * `partial`. Empty while `me` is not deciding. During an `ask each`, `me`
   * decides only until `me` has answered, and the legal targets come from the
   * move tree of `me` alone (section 7.2). `null` when the binding
   * passes that parameter inside a larger expression, such as `bid(n + 1)`;
   * test values with `isLegal` then. Example:
   * `legalTargets("commit", {})` lists the amounts `me` may bid.
   */
  legalTargets<K extends EventName<E>, Q extends PartialArgs<E[K]>>(
    event: K,
    partial: Q & ([NextParam<E[K], Q>] extends [never] ? never : unknown),
  ): Promise<readonly NextParam<E[K], Q>[] | null>;

  /** Whether `args` make a legal move through this instance's binding. */
  isLegal<K extends EventName<E>>(event: K, args: ArgsOf<E[K]>): Promise<boolean>;

  /** Calls `callback` each time the move tree of `me` changes. */
  onLegalChange(callback: () => void): Unsubscribe;

  /** The blob URL of a package asset, such as `"art/back.png"`, or null if the package has none. */
  asset(path: string): string | null;

  /** Picks the string of `text` for the player's language (section 3.7). For labels that do not come through props. */
  text(text: Text): string;

  /** The label of an enum member in the player's language. */
  enumLabel(enumName: string, member: string): string;

  /** The current size of the instance. */
  readonly size: Size;

  readonly env: Environment;
}

/** Where the part draws: a DOM element in an iframe, or a canvas in a Worker. */
export type PartRoot =
  | { readonly kind: "element"; readonly element: HTMLElement }
  | { readonly kind: "canvas"; readonly canvas: OffscreenCanvas };

/**
 * The default export of a custom part module (section 16.2). Props are
 * copies, so changing them has no effect.
 */
export interface PartModule<P, E extends EventsShape<E> = NoEvents> {
  /** Called once with the first props. Throwing here shows the fallback. */
  mount(root: PartRoot, props: P, host: Host<E>): void | Promise<void>;
  /** Called with new props when a value changes, at most once per animation frame. */
  update(props: P): void;
  /** Called when the space given to the instance changes. */
  resize(size: Size): void;
  /** Called when the instance leaves the layout. The frame is destroyed after it. */
  unmount(): void;
}

/**
 * The structured-clone messages between the host page and the frame (section
 * 16.6). The API above wraps them, so a part never sends them itself.
 *
 * Order: the frame sends `ready` when the module has loaded. The host sends
 * `mount`. The frame answers `mounted` or `failed`. After that the host sends
 * `update`, `resize`, `legal_change`, `ping`, and results, and finally
 * `unmount`. A `ping` without a `pong` within 2 seconds stops the instance and
 * shows the fallback.
 */
export type RequestId = Brand<number, "RequestId">;

export type HostToFrame<P, E extends EventsShape<E>> =
  | {
      readonly type: "mount";
      readonly props: P;
      readonly size: Size;
      readonly env: Environment;
      /** A canvas is transferred when the instance runs in a Worker. */
      readonly canvas: OffscreenCanvas | null;
      /** Package path to blob URL. */
      readonly assets: { readonly [path: string]: string };
      /** Enum name to member name to label, for the enums in `P` and `E`. */
      readonly enumLabels: { readonly [enumName: string]: { readonly [member: string]: Text } };
    }
  | { readonly type: "update"; readonly props: P }
  | { readonly type: "resize"; readonly size: Size }
  | { readonly type: "unmount" }
  | { readonly type: "ping"; readonly seq: number }
  | { readonly type: "legal_change" }
  | { readonly type: "emit_result"; readonly id: RequestId; readonly result: EmitResult }
  | { readonly type: "is_legal_result"; readonly id: RequestId; readonly legal: boolean }
  | {
      [K in EventName<E>]: {
        readonly type: "legal_targets_result";
        readonly id: RequestId;
        readonly event: K;
        readonly values: readonly E[K][number]["type"][] | null;
      };
    }[EventName<E>];

export type FrameToHost<E extends EventsShape<E>> =
  | { readonly type: "ready" }
  | { readonly type: "mounted" }
  | { readonly type: "failed"; readonly stage: "load" | "mount" | "update" | "resize"; readonly message: string }
  | { readonly type: "pong"; readonly seq: number }
  | {
      [K in EventName<E>]:
        | { readonly type: "emit"; readonly id: RequestId; readonly event: K; readonly args: ArgsOf<E[K]> }
        | { readonly type: "is_legal"; readonly id: RequestId; readonly event: K; readonly args: ArgsOf<E[K]> }
        | {
            readonly type: "legal_targets";
            readonly id: RequestId;
            readonly event: K;
            readonly partial: PartialArgs<E[K]>;
          };
    }[EventName<E>];

/**
 * Generated examples. These are the types the platform generates for the two
 * parts in `examples/sealed_bids.kmj`. They are not part of the API.
 *
 * ```
 * part BidDial from "parts/bid-dial.ts":
 *   props:
 *     coins: int
 *     sealed: bool
 *   events:
 *     commit(amount: int)
 *   fallback: Counter(coins)
 *
 * part Hourglass from "parts/hourglass.ts":
 *   props:
 *     remaining_ms: int
 *     total_ms: int
 *   fallback: Timer(remaining_ms: remaining_ms, total_ms: total_ms)
 * ```
 *
 * The third part is not in the examples. It shows the view types `text` and
 * `color` as props (section 15.2).
 *
 * ```
 * part Banner from "parts/banner.ts":
 *   props:
 *     caption: text
 *     tint: color
 * ```
 */
export declare namespace GeneratedExamples {
  interface BidDialProps {
    readonly coins: number;
    readonly sealed: boolean;
  }
  interface BidDialEvents {
    readonly commit: readonly [Param<"amount", number>];
  }
  type BidDialHost = Host<BidDialEvents>;
  /** `parts/bid-dial.ts` default-exports a value of this type. */
  type BidDial = PartModule<BidDialProps, BidDialEvents>;

  interface HourglassProps {
    readonly remaining_ms: number;
    readonly total_ms: number;
  }
  type HourglassEvents = NoEvents;
  type HourglassHost = Host<HourglassEvents>;
  /** `parts/hourglass.ts` default-exports a value of this type. */
  type Hourglass = PartModule<HourglassProps, HourglassEvents>;

  interface BannerProps {
    /** The text in the player's language. */
    readonly caption: string;
    readonly tint: CssColor;
  }
  type BannerEvents = NoEvents;
  type BannerHost = Host<BannerEvents>;
  /** `parts/banner.ts` default-exports a value of this type. */
  type Banner = PartModule<BannerProps, BannerEvents>;
}
