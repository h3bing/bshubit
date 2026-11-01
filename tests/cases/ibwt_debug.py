s = b'BANANA'
n = len(s)
print('input:', s, 'n', n)

# BWT forward
rots = [(s[i:] + s[:i], i) for i in range(n)]
rots.sort(key=lambda x: (x[0], x[1]))
print('sorted rots:')
for j, (r, ri) in enumerate(rots):
    print(f'  {j}: rot={r} idx={ri} last_byte={hex(s[(ri + n - 1) % n])}')
last = bytes(s[(ri + n - 1) % n] for _, ri in rots)
op = [j for j, (_, ri) in enumerate(rots) if ri == 0][0]
print('last bytes:', list(last), 'origPtr:', op)

# IBWT - try the standard algorithm
count = [0] * 256
for b in last:
    count[b] += 1
total = 0
first_pos = [0] * 256
for i in range(256):
    first_pos[i] = total
    total += count[i]

print('first_pos A:', first_pos[65], 'B:', first_pos[66], 'N:', first_pos[78])

next_arr = [0] * n
pos = first_pos.copy()
for i in range(n):
    b = last[i]
    next_arr[pos[b]] = i
    pos[b] += 1
print('next_arr:', next_arr)

result = bytearray(n)
idx = op
print('trace: start idx=', idx)
for i in range(n - 1, -1, -1):
    idx = next_arr[idx]
    result[i] = last[idx]
    print(f'  i={i} next_idx={idx} byte={hex(last[idx])} chr={chr(last[idx])}')
print('result:', bytes(result))
print('eq:', bytes(result) == s)

# Alternative IBWT approach: start from last row directly
print()
print('=== Alternative IBWT approach ===')
# The last column sorted gives first column
first_col = sorted(last)
print('first_col:', list(first_col))
# Build transition array: for each row, compute row of preceding character
next_idx = [0] * n
# For each character in first column, find its occurrence in last column
# Use count-based tracking
for i in range(n):
    c = first_col[i]
    # Find which occurrence of c in last column corresponds
    occ = 0
    for j in range(i + 1):
        if first_col[j] == c:
            occ += 1
    # Find the occ-th occurrence of c in last column
    cnt = 0
    for j in range(n):
        if last[j] == c:
            if cnt == occ - 1:
                next_idx[i] = j
                break
            cnt += 1
print('next_idx:', next_idx)

result2 = bytearray(n)
row = op
for i in range(n):
    result2[i] = first_col[row]
    row = next_idx[row]
print('result2:', bytes(result2))
print('eq2:', bytes(result2) == s)
