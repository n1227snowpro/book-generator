<?php
// ── Auto-deploy endpoint ──────────────────────────────────────────────────────
// Two ways to trigger:
//   1. GitHub webhook (POST, X-Hub-Signature-256 header)
//   2. Manual: GET /auto-deploy.php?token=DEPLOY_TOKEN

// Both keys live only in config.php on the server (never committed).
require __DIR__ . '/config.php';
$deploy_token  = defined('DEPLOY_TOKEN')  ? DEPLOY_TOKEN  : '';
$deploy_secret = defined('DEPLOY_SECRET') ? DEPLOY_SECRET : '';
define('WEB_DIR',       __DIR__);
define('BRANCH',        'main');

header('Content-Type: text/plain');

// ── Auth ──────────────────────────────────────────────────────────────────────
$manual = $deploy_token !== '' && hash_equals($deploy_token, (string)($_GET['token'] ?? ''));

if (!$manual) {
    $sig     = $_SERVER['HTTP_X_HUB_SIGNATURE_256'] ?? '';
    $payload = file_get_contents('php://input');
    $expected = 'sha256=' . hash_hmac('sha256', $payload, $deploy_secret);
    if ($deploy_secret === '' || !hash_equals($expected, $sig)) {
        http_response_code(401);
        exit("Unauthorized\n");
    }
    // Only deploy on push to main
    $data = json_decode($payload, true);
    $ref  = $data['ref'] ?? '';
    if ($ref && $ref !== 'refs/heads/' . BRANCH) {
        exit("Ignored: not main branch\n");
    }
}

// ── Deploy: fetch + reset --hard in the web dir ───────────────────────────────
$dir = escapeshellarg(WEB_DIR);
$cmd = "cd {$dir} && git fetch origin " . BRANCH
     . " && git reset --hard origin/" . BRANCH
     . " 2>&1";

$output = shell_exec($cmd);
$ts     = date('Y-m-d H:i:s');
file_put_contents('/tmp/deploy.log', "{$ts}\n{$output}\n", FILE_APPEND);

echo "OK\n{$output}";
