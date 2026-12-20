"""Canonical bytes of the tic_tac_toe initial state, following SEMANTICS.md sections 2.2 and 3.1."""
import hashlib
import struct


def u8(v): return struct.pack(">B", v)
def u32(v): return struct.pack(">I", v)
def i32(v): return struct.pack(">i", v)
def u64(v): return struct.pack(">Q", v)
def boolean(v): return u8(1 if v else 0)
def string(s): b = s.encode("utf-8"); return u32(len(b)) + b
def vec(items): return u32(len(items)) + b"".join(items)
def none(): return u8(0)
def some(b): return u8(1) + b
def variant(i, *fields): return u8(i) + b"".join(fields)


seed = bytes(range(32))

cell = vec([]) + vec([]) + vec([])            # Cell { pieces: [], fields: [], stores: [] }
zone_board = variant(3, vec([cell] * 9))      # Zone::Spatial

# Turn { limit: Some(1), done: 0, end_turn: false, moved: false }
turn = some(some(i32(1)) + i32(0) + boolean(False) + boolean(False))

cursor = vec([
    variant(0, u32(1)),                                       # Root { next: 1 }
    variant(5, string("f1"), variant(4, u32(1)),              # Turns { node, stage: Await { seq: 1 } }
            u32(0), u32(0), u32(0), turn),                    # seat, idle, positions, turn
])

exec_ = vec([]) + vec([]) + none()            # Exec { frames, queue, waiting }

state = b"".join([
    u32(1),            # format
    u32(2),            # player_count
    vec([]),           # options
    variant(0),        # Status::Running
    seed, u64(0),      # Rng
    u32(1),            # last_seq
    u32(0),            # move_count
    i32(1),            # turn_number
    boolean(False),    # flow_done
    vec([]),           # pieces
    vec([zone_board]), # zones
    vec([]),           # vars
    vec([]),           # var_stores
    cursor,
    exec_,
])

data = b"KMJS" + state
print("length", len(data))
print("sha256", hashlib.sha256(data).hexdigest())
print(data.hex())

# Value example from section 3.1: [3, players[1]]
print("value example", (variant(9, vec([variant(2, i32(3)), variant(4, u32(1))]))).hex())
