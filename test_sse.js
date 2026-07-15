const fs = require('fs');
async function test() {
  const res = await fetch("http://127.0.0.1:8000/api/chat/test-session/stream");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let lineBuffer = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    let chunk = decoder.decode(value, { stream: true });
    console.log("CHUNK:", JSON.stringify(chunk));
  }
}
test();
