import os
import http.server
import socketserver
import urllib.request
import urllib.error
import json

API_KEY = os.environ.get("GEMINI_API_KEY", "")

HTML_PAGE = """<!DOCTYPE html>
<html lang="bn">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Smart Study Helper</title>
    <style>
        body { font-family: sans-serif; padding: 20px; background: #121212; color: #fff; max-width: 600px; margin: auto; }
        .box { background: #1e1e1e; padding: 15px; border-radius: 10px; border: 1px solid #333; margin-bottom: 15px; }
        input[type="file"] { width: 100%; color: #ccc; margin-top: 8px; }
        textarea { width: 100%; height: 110px; padding: 12px; border-radius: 8px; border: 1px solid #333; background: #1e1e1e; color: #fff; box-sizing: border-box; font-size: 15px; margin-top: 8px; }
        .btn-group { display: flex; gap: 10px; }
        button { flex: 1; padding: 14px; border: none; border-radius: 8px; font-size: 15px; font-weight: bold; cursor: pointer; color: white; }
        .btn-sum { background: #4CAF50; }
        .btn-quiz { background: #2196F3; }
        #output { margin-top: 20px; padding: 18px; background: #1e1e1e; border-radius: 10px; line-height: 1.7; border: 1px solid #333; font-size: 15px; }
        #output b { color: #81C784; }
    </style>
</head>
<body>
    <h2>স্মার্ট স্টাডি অ্যাসিস্ট্যান্ট</h2>

    <div class="box">
        <label><strong>১. অধ্যায়ের PDF বা বইয়ের ছবি দিন:</strong></label>
        <input type="file" id="fileInput" accept="application/pdf,image/*">
    </div>

    <div class="box">
        <label><strong>২. অথবা লেখা / টপিক লিখুন:</strong></label>
        <textarea id="chapterInput" placeholder="এখানে বইয়ের লেখা পেস্ট করুন বা টপিকের নাম লিখুন..."></textarea>
    </div>

    <div class="btn-group">
        <button class="btn-sum" onclick="process('summary')">সহজ করে বুঝিয়ে দাও</button>
        <button class="btn-quiz" onclick="process('quiz')">৫টি MCQ কুইজ দাও</button>
    </div>

    <div id="output">ফলাফল এখানে দেখাবে...</div>

    <script>
        function fileToBase64(file) {
            return new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.readAsDataURL(file);
                reader.onload = () => resolve(reader.result.split(',')[1]);
                reader.onerror = error => reject(error);
            });
        }

        function formatText(text) {
            return text
                .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
                .replace(/\*\*(.*?)\*\*/g, "<b>$1</b>")
                .replace(/^\* /gm, "• ")
                .replace(/\n/g, "<br>");
        }

        async function process(mode) {
            const text = document.getElementById("chapterInput").value;
            const file = document.getElementById("fileInput").files[0];
            const outputDiv = document.getElementById("output");

            if (!text.trim() && !file) {
                outputDiv.innerText = "দয়া করে একটি PDF বা ছবি সিলেক্ট করুন অথবা কিছু লেখা দিন।";
                return;
            }

            outputDiv.innerText = mode === 'quiz' ? "অপেক্ষা করুন, কুইজ তৈরি হচ্ছে..." : "অপেক্ষা করুন, পড়া সহজ করে সাজানো হচ্ছে...";

            let fileBase64 = null;
            let mimeType = null;
            if (file) {
                fileBase64 = await fileToBase64(file);
                mimeType = file.type;
            }

            try {
                const res = await fetch("/process", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: text, file: fileBase64, mime: mimeType, mode: mode })
                });
                const data = await res.json();
                outputDiv.innerHTML = formatText(data.result);
            } catch (e) {
                outputDiv.innerText = "সমস্যা হয়েছে: " + e.message;
            }
        }
    </script>
</body>
</html>"""

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        if self.path == "/process":
            content_length = int(self.headers["Content-Length"])
            post_data = json.loads(self.rfile.read(content_length).decode("utf-8"))
            chapter_text = post_data.get("text", "")
            file_base64 = post_data.get("file", None)
            mime_type = post_data.get("mime", "application/pdf")
            mode = post_data.get("mode", "summary")

            host = "generative" + "language." + "googleapis." + "com"
            path = "/v1beta/models/gemini-3.5-flash-lite:generateContent"
            url = chr(104)+chr(116)+chr(116)+chr(112)+chr(115)+chr(58)+chr(47)+chr(47) + host + path + "?key=" + API_KEY.strip()
            
            parts = []
            if file_base64:
                parts.append({
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": file_base64
                    }
                })
            
            if mode == "quiz":
                prompt = f"প্রদত্ত অধ্যায়, ছবি বা টপিকের ওপর ভিত্তি করে শিক্ষার্থীদের অনুশীলনের জন্য ৫টি গুরুত্বপূর্ণ MCQ প্রশ্ন তৈরি করো (প্রতিটি প্রশ্নের ৪টি অপশন থাকবে এবং একদম নিচে সঠিক উত্তরগুলো দেওয়া থাকবে)।\n{chapter_text}"
            else:
                prompt = f"প্রদত্ত অধ্যায়, ছবি বা টপিকটি একজন শিক্ষার্থীকে খুব সহজ ভাষায় সংক্ষেপে (In-short) পয়েন্ট আকারে বুঝিয়ে দাও।\n{chapter_text}"
                
            parts.append({"text": prompt})

            payload = json.dumps({"contents": [{"parts": parts}]}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

            try:
                with urllib.request.urlopen(req) as resp:
                    resp_data = json.loads(resp.read().decode("utf-8"))
                    answer = resp_data["candidates"][0]["content"]["parts"][0]["text"]
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8")
                answer = f"HTTP Error {e.code}: {err_body}"
            except Exception as e:
                answer = f"Error: {str(e)}"

            self.send_response(200)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"result": answer}).encode("utf-8"))

print("Smart Study App is running at http://localhost:int(os.environ.get("PORT", 8080))")
socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", int(os.environ.get("PORT", 8080))), Handler) as httpd:
    httpd.serve_forever()
