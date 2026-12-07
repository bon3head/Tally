import hashlib, unittest
from harness import merkle as M


def leaves(n):
    return [M.leaf_hash(hashlib.sha256(str(i).encode()).digest()) for i in range(n)]


class TestMerkle(unittest.TestCase):
    def test_consistency_all_pairs(self):
        L = leaves(64)
        for n in range(2, 65):
            root_n = M.mth(L[:n])
            for m in range(1, n):
                p = M.consistency_proof(m, L[:n])
                self.assertTrue(M.verify_consistency(m, n, M.mth(L[:m]), root_n, p), (m, n))

    def test_consistency_bitflips_fail(self):
        L = leaves(37)
        for m, n in [(1, 2), (3, 7), (8, 16), (13, 37), (32, 37)]:
            p = M.consistency_proof(m, L[:n])
            r1, r2 = M.mth(L[:m]), M.mth(L[:n])
            for i in range(len(p)):
                for bit in (0, 7, 255):
                    q = list(p)
                    b = bytearray(q[i]); b[bit // 8] ^= 1 << (bit % 8); q[i] = bytes(b)
                    self.assertFalse(M.verify_consistency(m, n, r1, r2, q))
            bad = bytearray(r2); bad[0] ^= 1
            self.assertFalse(M.verify_consistency(m, n, r1, bytes(bad), p))

    def test_inclusion_all(self):
        L = leaves(33)
        for n in range(1, 34):
            root = M.mth(L[:n])
            for i in range(n):
                self.assertTrue(M.verify_inclusion(i, n, L[i], root, M.inclusion_proof(i, L[:n])), (i, n))
            if n > 1:
                self.assertFalse(M.verify_inclusion(0, n, L[1], root, M.inclusion_proof(0, L[:n])))


if __name__ == "__main__":
    unittest.main()
