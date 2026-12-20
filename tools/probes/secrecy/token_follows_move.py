#!/usr/bin/env python3
"""Probe: the token of a public piece variable changes exactly when its card moves.

Witness game: cases/token_follows_move.kmj

    var marked: Card? = none          # public, set in setup to a random card of the hidden deck
    action take():
      do:
        draw 1 from deck to current.hand

The probe computes the projections of seat 1 with the handle and token formulas
of SEMANTICS.md sections 11.3 and 11.4, before and after seat 0 draws, in two
states that differ only in which hidden card `marked` holds.

Exit 1: seat 1 tells the two states apart, because the token changes if and only
if the drawn card is the marked card. SEMANTICS 11.4 says the token links the
variable to no zone position.
Exit 0: the two states give seat 1 the same observation, or the claim is gone.
"""
import hashlib
import hmac
import os
import re
import struct
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return f.read()


def section(text, number):
    m = re.search(r'^(#+) %s .*$' % re.escape(number), text, re.M)
    if not m:
        sys.exit('probe cannot find section %s' % number)
    level = len(m.group(1))
    end = re.search(r'^#{1,%d} ' % level, text[m.end():], re.M)
    return text[m.end():m.end() + end.start()] if end else text[m.end():]


def mac(key, msg):
    return hmac.new(key, msg, hashlib.sha256).digest()[:16].hex()


def handle(key, piece, seat, epoch):
    return 'h:' + mac(key, b'komaji-handle-v1' + struct.pack('>IBII', piece, 0, seat, epoch))


def token(key, slot, piece, seat, epoch):
    return 't:' + mac(key, b'komaji-token-v1' + b'\x00' + struct.pack('>IIBII', slot, piece, 0, seat, epoch))


sem = read('specs/komaji/SEMANTICS.md')
spec = read('specs/komaji/SPEC.md')
s113, s114 = section(sem, '11.3'), section(sem, '11.4')
KEY = b'\x42' * 32

ex_h = re.search(r'piece (\d+), seat (\d+), epoch (\d+)\. The message is `[0-9a-f]+`, and the handle is `(h:[0-9a-f]+)`', s113)
ex_t = re.search(r'the token of piece (\d+) in variable slot (\d+) for seat (\d+), (?:at epoch (\d+)|after (\d+) stores into the slot)\. The message is `[0-9a-f]+`, and the token is `(t:[0-9a-f]+)`', s114)
if not ex_h or handle(KEY, int(ex_h.group(1)), int(ex_h.group(2)), int(ex_h.group(3))) != ex_h.group(4):
    sys.exit('probe cannot reproduce the handle example of SEMANTICS 11.3')
if not ex_t or token(KEY, int(ex_t.group(2)), int(ex_t.group(1)), int(ex_t.group(3)), int(ex_t.group(4) or ex_t.group(5))) != ex_t.group(6):
    sys.exit('probe cannot reproduce the token example of SEMANTICS 11.4')
print('the probe reproduces the handle and token examples of SEMANTICS 11.3 and 11.4')

epoch_on_move = 'It grows by 1 each time the piece enters a different container' in s113
token_reads_epoch = re.search(r'u32 epoch\s+big-endian, the epoch of the piece', s114) is not None
claim = 'The token links the variable to no zone position' in s114
print('SEMANTICS 11.3, the epoch grows when the piece enters another container:', epoch_on_move)
print('SEMANTICS 11.4, the token holds the epoch of the piece:', token_reads_epoch)
print('SEMANTICS 11.4 says "The token links the variable to no zone position":', claim)


def observe(marked):
    """What seat 1 receives around `take` by seat 0. Deck 10, 11, 12 from the bottom, all at epoch 1."""
    viewer, slot = 1, 0
    epoch = {10: 1, 11: 1, 12: 1}
    stores = 0                                                       # `take` sets no variable
    before = token(KEY, slot, marked, viewer, epoch[marked] if token_reads_epoch else stores)
    deck_before = [handle(KEY, p, viewer, epoch[p]) for p in (10, 11, 12)]
    drawn = 12
    leave = handle(KEY, drawn, viewer, epoch[drawn])                  # Leave, the snapshot before the move
    if epoch_on_move:
        epoch[drawn] += 1
    enter = handle(KEY, drawn, viewer, epoch[drawn])                  # Enter, in the owner_only hand of seat 0
    after = token(KEY, slot, marked, viewer, epoch[marked] if token_reads_epoch else stores)
    return {'leave is the top handle': leave == deck_before[2], 'enter is a new handle': enter not in deck_before,
            'token of marked changed': before != after}


worlds = {'marked is the top card (12)': 12, 'marked is the bottom card (10)': 10}
seen = {name: observe(m) for name, m in worlds.items()}
for name, obs in seen.items():
    print('  %-31s seat 1 observes %s' % (name, obs))
a, b = seen.values()
leak = a != b
print('seat 1 tells the two states apart:', leak)
if leak and claim:
    print('DEFECT: the token changes with the drawn handle, so seat 1 learns that `marked` is the card now in the hand of seat 0')
    sys.exit(1)
print('no defect')
