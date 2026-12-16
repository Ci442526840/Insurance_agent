-- 修复 demo 账号密码：旧版占位符是 bcrypt 格式，应用层用 argon2(IDA)，无法校验通过。
-- 本脚本把 demo 的 password_hash 换成 argon2id 格式的 "demo123"，可重复执行（幂等）。
-- 执行方式（在项目根目录，用 stdin 传入容器，无需 docker cp）：
--   docker exec -i hm-postgres psql -U insurance -d insurance < deploy/postgres/migrations/001_fix_demo_password.sql

UPDATE users
SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$xOZiocflWauqUytFTwI1qA$rsaIoNGaUD6EYqmsVfonPqILSEQa/FFWwdyXJ+GCNNg',
    status = 'active',
    updated_at = CURRENT_TIMESTAMP
WHERE username = 'demo';

-- 若数据库里还没有 demo 账号（例如 init 脚本被跳过），补建一条
INSERT INTO users (username, email, password_hash, display_name, status)
SELECT 'demo', 'demo@example.com',
       '$argon2id$v=19$m=65536,t=3,p=4$xOZiocflWauqUytFTwI1qA$rsaIoNGaUD6EYqmsVfonPqILSEQa/FFWwdyXJ+GCNNg',
       '演示用户', 'active'
WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'demo');

-- 验证结果：应显示 argon2id 开头的 hash
SELECT id, username, left(password_hash, 20) AS hash_prefix, status FROM users WHERE username = 'demo';
