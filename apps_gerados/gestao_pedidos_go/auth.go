package main

import (
    "crypto/hmac"
    "crypto/rand"
    "crypto/sha256"
    "encoding/base64"
    "encoding/binary"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "strings"
    "time"
)

const pbkdf2Iter = 120000

func pbkdf2SHA256(password, salt []byte, iter int) []byte {
    var blk [4]byte
    binary.BigEndian.PutUint32(blk[:], 1)

    mac := hmac.New(sha256.New, password)
    mac.Write(salt)
    mac.Write(blk[:])
    u := mac.Sum(nil)

    t := make([]byte, len(u))
    copy(t, u)

    for i := 2; i <= iter; i++ {
        mac.Reset()
        mac.Write(u)
        u = mac.Sum(nil)
        for j := range t {
            t[j] ^= u[j]
        }
    }
    return t
}

func randomHex(nBytes int) string {
    b := make([]byte, nBytes)
    _, _ = rand.Read(b)
    return hex.EncodeToString(b)
}

func HashPassword(password string) string {
    salt := make([]byte, 16)
    _, _ = rand.Read(salt)
    dk := pbkdf2SHA256([]byte(password), salt, pbkdf2Iter)
    return fmt.Sprintf("%s$%s", hex.EncodeToString(salt), hex.EncodeToString(dk))
}

func VerifyPassword(password, stored string) bool {
    parts := strings.SplitN(stored, "$", 2)
    if len(parts) != 2 {
        return false
    }
    salt, err := hex.DecodeString(parts[0])
    if err != nil {
        return false
    }
    expected, err := hex.DecodeString(parts[1])
    if err != nil {
        return false
    }
    cand := pbkdf2SHA256([]byte(password), salt, pbkdf2Iter)
    return hmac.Equal(cand, expected)
}

type TokenPayload struct {
    Sub  string `json:"sub"`
    Role string `json:"role"`
    Exp  int64  `json:"exp"`
}

func CreateToken(username, role, secret string, ttlSec int64) string {
    p := TokenPayload{
        Sub:  username,
        Role: role,
        Exp:  time.Now().Unix() + ttlSec,
    }
    rawJSON, _ := json.Marshal(p)
    raw := base64.RawURLEncoding.EncodeToString(rawJSON)

    mac := hmac.New(sha256.New, []byte(secret))
    mac.Write([]byte(raw))
    sig := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
    return raw + "." + sig
}

func VerifyToken(token, secret string) (*TokenPayload, bool) {
    parts := strings.SplitN(token, ".", 2)
    if len(parts) != 2 {
        return nil, false
    }
    raw, sigB64 := parts[0], parts[1]
    mac := hmac.New(sha256.New, []byte(secret))
    mac.Write([]byte(raw))
    expected := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
    if !hmac.Equal([]byte(sigB64), []byte(expected)) {
        return nil, false
    }
    dec, err := base64.RawURLEncoding.DecodeString(raw)
    if err != nil {
        return nil, false
    }
    var p TokenPayload
    if err := json.Unmarshal(dec, &p); err != nil {
        return nil, false
    }
    if p.Exp < time.Now().Unix() {
        return nil, false
    }
    return &p, true
}
