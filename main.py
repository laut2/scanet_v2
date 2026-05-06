import os
import sys
import subprocess
import re
import threading
import webbrowser
import platform
import csv
import urllib.request
import urllib.error  # 추가: API 에러 방어용
import json  # 추가: 데이터 통신용
from datetime import datetime, timedelta
import tkinter.messagebox as messagebox  # 추가: GUI 경고 팝업용
import customtkinter as ctk

def resource_path(relative_path):
    """PyInstaller onefile 실행 시 임시 압축 해제 경로를 반환"""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)

def get_desktop_path():
    return os.path.join(os.path.expanduser("~"), "Desktop", "KINEZ_Reports")

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")


# ==========================================
# 🛡️ [KINEZ SCANET 라이선스 보안 시스템]
# ==========================================
LICENSE_FILE = "scanet_license.json"
# Phase 2에서 구축할 우분투 라이선스 서버 주소 (추후 변경)
LICENSE_SERVER_URL = "http://103.232.65.124:5001"

def api_post(endpoint, data):
    """requests 라이브러리 없이 가벼운 내장 모듈만 사용하여 통신"""
    url = f"{LICENSE_SERVER_URL}{endpoint}"
    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), 
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.getcode(), json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}

def renew_license_in_background(key):
    """인터넷 연결 시 백그라운드에서 7일 연장 (조용히 처리)"""
    status, result = api_post("/renew", {"key": key})
    if status == 200:
        with open(LICENSE_FILE, 'w') as f:
            json.dump({"key": key, "expires_at": result.get('expires_at')}, f)
    elif status == 403:
        # 퇴사자 처리: 서버가 403(차단)을 내리면 로컬 라이선스 즉시 파기
        if os.path.exists(LICENSE_FILE):
            os.remove(LICENSE_FILE)

def prompt_for_license():
    """최초 실행 시 예쁜 CTk 팝업으로 라이선스 키 입력받기"""
    # 메인 화면이 뜨기 전 임시 투명 창 생성
    temp_app = ctk.CTk()
    temp_app.withdraw() 
    
    # GUI 입력창 호출
    dialog = ctk.CTkInputDialog(text="SCANET 보안 라이선스 키를 입력하세요:", title="KINEZ 인증")
    key_input = dialog.get_input()
    
    if not key_input:
        sys.exit() # 취소 누르면 실행 불가
        
    # 서버에 검증 요청
    status, result = api_post("/register", {"key": key_input})
    if status == 200:
        with open(LICENSE_FILE, 'w') as f:
            json.dump({"key": key_input, "expires_at": result.get('expires_at')}, f)
        messagebox.showinfo("인증 성공", "라이선스가 정상 등록되었습니다!\nSCANET 엔진을 기동합니다.")
        temp_app.destroy()
    else:
        messagebox.showerror("인증 실패", "유효하지 않은 키이거나 네트워크 연결이 없습니다.")
        sys.exit()

def verify_and_enforce_license():
    """앱 메인 화면이 실행되기 전 가장 먼저 거치는 관문"""
    if not os.path.exists(LICENSE_FILE):
        prompt_for_license()
        return

    try:
        with open(LICENSE_FILE, 'r') as f:
            data = json.load(f)
            key = data.get('key')
            expire_str = data.get('expires_at')
            
        expire_date = datetime.strptime(expire_str, "%Y-%m-%d %H:%M:%S")
        
        # 7일 초과 오프라인 만료 검사
        if datetime.now() > expire_date:
            temp_app = ctk.CTk()
            temp_app.withdraw()
            messagebox.showerror("보안 경고", "라이선스가 만료되었습니다. 관리자에게 문의하세요.")
            sys.exit()
            
        # 검증 통과 시 백그라운드 갱신 스레드 실행
        threading.Thread(target=renew_license_in_background, args=(key,), daemon=True).start()
        
    except Exception:
        temp_app = ctk.CTk()
        temp_app.withdraw()
        messagebox.showerror("오류", "라이선스 파일이 손상되었습니다.")
        sys.exit()

# ----------------------------------------------------
# 🛑 메인 UI를 그리기 전에 라이선스부터 철저하게 검문합니다!
# ----------------------------------------------------
verify_and_enforce_license()

class ScanetProDashboard(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SCANET PRO - Enterprise Agent")
        self.geometry("850x700")
        self.resizable(False, False)
        self.configure(fg_color="#111827")

        try:
            import tkinter as tk
            self._icon = tk.PhotoImage(file=resource_path('k_logo.png'))
            self.iconphoto(True, self._icon)
        except Exception:
            pass

        self.vendor_cache = {} # 제조사 API 고속 캐싱용 메모리

        # 1. 헤더 영역
        self.header_top = ctk.CTkFrame(self, corner_radius=0, fg_color="#1F2937", height=70)
        self.header_top.pack(side="top", fill="x")
        self.header_top.pack_propagate(False)

        self.header_inner = ctk.CTkFrame(self.header_top, fg_color="transparent")
        self.header_inner.pack(side="left", padx=30, pady=15)

        ctk.CTkLabel(self.header_inner, text="KINEZ", font=ctk.CTkFont(size=22, weight="bold", family="Segoe UI"), text_color="#3B82F6").pack(side="left")
        ctk.CTkLabel(self.header_inner, text="|", font=ctk.CTkFont(size=22, family="Segoe UI"), text_color="#4B5563").pack(side="left", padx=(10, 10))
        ctk.CTkLabel(self.header_inner, text="ENTERPRISE\nSOLUTIONS", font=ctk.CTkFont(size=10, weight="bold", family="Segoe UI"), text_color="#9CA3AF", justify="left").pack(side="left")

        # 2. 메인 컨텐츠 영역
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=30)

        self.title_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.title_frame.pack(fill="x", pady=(25, 20))
        
        ctk.CTkLabel(self.title_frame, text="SCANET PRO - ENTERPRISE AGENT", font=ctk.CTkFont(size=24, weight="bold", family="Segoe UI"), text_color="#F9FAFB").pack(anchor="w")
        ctk.CTkLabel(self.title_frame, text="Internal Enterprise Network Discovery and Mapping Tool", font=ctk.CTkFont(size=13, family="Segoe UI"), text_color="#9CA3AF").pack(anchor="w", pady=(5, 0))

        # 3. Card 1: Configuration
        self.card_config = ctk.CTkFrame(self.main_container, corner_radius=10, fg_color="#1F2937", border_width=1, border_color="#374151")
        self.card_config.pack(fill="x", pady=(0, 20))
        
        ctk.CTkLabel(self.card_config, text="1. Scan Configuration", font=ctk.CTkFont(size=15, weight="bold", family="Segoe UI"), text_color="#E5E7EB").grid(row=0, column=0, sticky="w", padx=20, pady=(15, 10), columnspan=3)

        fields = [("Client Name", "KINEZ_Client", 220), ("Target Router IP", "192.168.1.1", 140), ("SNMP Community", "public", 200)]
        self.entries = {}

        for i, (label, default, width) in enumerate(fields):
            ctk.CTkLabel(self.card_config, text=label, font=ctk.CTkFont(size=12), text_color="#9CA3AF").grid(row=1, column=i, sticky="w", padx=20 if i!=1 else 10)
            if i == 1:
                f = ctk.CTkFrame(self.card_config, fg_color="transparent")
                f.grid(row=2, column=i, padx=10, pady=(0, 20), sticky="w")
                e = ctk.CTkEntry(f, width=width, fg_color="#111827", border_color="#374151")
                e.pack(side="left")
                ctk.CTkButton(f, text="Detect", width=60, fg_color="#374151", text_color="#F3F4F6", hover_color="#4B5563", command=self.auto_detect_ip).pack(side="left", padx=5)
            else:
                e = ctk.CTkEntry(self.card_config, width=width, fg_color="#111827", border_color="#374151", show="*" if i==2 else None)
                e.grid(row=2, column=i, padx=20, pady=(0, 20), sticky="w")
            e.insert(0, default)
            self.entries[label] = e

        # 4. Card 2: Logs & Metrics
        self.card_result = ctk.CTkFrame(self.main_container, corner_radius=10, fg_color="#1F2937", border_width=1, border_color="#374151")
        self.card_result.pack(fill="both", expand=True, pady=(0, 25))
        
        ctk.CTkLabel(self.card_result, text="2. Execution Logs & Metrics", font=ctk.CTkFont(size=15, weight="bold", family="Segoe UI"), text_color="#E5E7EB").pack(anchor="w", padx=20, pady=(15, 5))

        self.split_frame = ctk.CTkFrame(self.card_result, fg_color="transparent")
        self.split_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.log_area = ctk.CTkTextbox(self.split_frame, font=ctk.CTkFont(family="Consolas", size=12), fg_color="#111827", border_color="#374151", border_width=1, text_color="#10B981")
        self.log_area.pack(side="left", fill="both", expand=True, padx=(0, 20))
        self.log_area.configure(state="disabled")

        self.metric_frame = ctk.CTkFrame(self.split_frame, width=220, corner_radius=8, fg_color="#111827", border_color="#374151", border_width=1)
        self.metric_frame.pack(side="right", fill="y")
        
        ctk.CTkLabel(self.metric_frame, text="ASSETS FOUND", font=ctk.CTkFont(size=11, weight="bold"), text_color="#6B7280").pack(pady=(35, 0))
        self.lbl_metric = ctk.CTkLabel(self.metric_frame, text="0", font=ctk.CTkFont(size=65, weight="bold"), text_color="#3B82F6")
        self.lbl_metric.pack(pady=(5, 10))
        
        self.start_btn = ctk.CTkButton(self.metric_frame, text="RUN SCAN", font=ctk.CTkFont(size=14, weight="bold"), height=45, fg_color="#2563EB", hover_color="#1D4ED8", command=self.start_scan_thread)
        self.start_btn.pack(side="bottom", fill="x", padx=20, pady=25)

        self.auto_detect_ip()

    def log(self, message):
        self.log_area.configure(state="normal")
        self.log_area.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.log_area.see("end")
        self.log_area.configure(state="disabled")
        self.update_idletasks()

    def auto_detect_ip(self):
        e = self.entries["Target Router IP"]
        e.delete(0, 'end')
        try:
            cmd = ['route', 'print'] if platform.system().lower() == 'windows' else ['netstat', '-rn']
            result = subprocess.check_output(cmd, text=True)
            match = re.search(r'0\.0\.0\.0\s+0\.0\.0\.0\s+([0-9\.]+)\s+' if platform.system().lower() == 'windows' else r'default\s+([0-9\.]+)\s+', result)
            ip = match.group(1) if match else "192.168.1.1"
            e.insert(0, ip)
            self.log(f"Auto-detected Gateway: {ip}")
        except: e.insert(0, "192.168.1.1")

    def resolve_vendor(self, mac):
        """MAC 주소를 기반으로 제조사(Vendor)를 추적하는 3단계 하이브리드 엔진"""
        mac_upper = mac.upper()
        prefix = mac_upper[:8]
        
        # 1. 캐시 확인 (중복 검색 방지)
        if prefix in self.vendor_cache:
            return self.vendor_cache[prefix]
            
        # 2. 사설 MAC(Private) 랜덤화 기기 필터링 (Apple/Android 최신 기기 등)
        if len(mac_upper) >= 2 and mac_upper[1] in "26AE":
            self.vendor_cache[prefix] = "Private"
            return "Private"
            
        # 3. 주요 엔터프라이즈 기기 오프라인 즉시 매칭 (API 속도 저하 방지)
        offline_db = {
            "B0:6E:BF": "ASUSTek COMPUTER INC.", "A8:BE:27": "Apple, Inc.",
            "9C:7B:EF": "Hewlett Packard", "E4:8D:8C": "MikroTik",
            "4C:5E:0C": "MikroTik", "CC:2D:E0": "MikroTik",
            "00:1A:A0": "VMware, Inc.", "00:50:56": "VMware, Inc.",
            "00:11:32": "Synology Incorporated", "00:01:42": "Cisco Systems, Inc"
        }
        if prefix in offline_db:
            self.vendor_cache[prefix] = offline_db[prefix]
            return offline_db[prefix]

        # 4. 온라인 MAC API 조회 폴백 (macvendors API)
        try:
            url = f"https://api.macvendors.com/{mac_upper}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            res = urllib.request.urlopen(req, timeout=1.5)
            vendor = res.read().decode('utf-8').strip()
            self.vendor_cache[prefix] = vendor
            return vendor
        except:
            self.vendor_cache[prefix] = "Unknown Device"
            return "Unknown Device"

    def start_scan_thread(self):
        self.start_btn.configure(state="disabled", text="SCANNING...")
        self.lbl_metric.configure(text="...")
        threading.Thread(target=self.run_engine, daemon=True).start()

    def get_snmp_arp(self, target_ip, community):
        devices = []
        try:
            cmd = ["snmpwalk", "-v2c", "-c", community, target_ip, "1.3.6.1.2.1.4.22.1.2"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.split('\n'):
                    if "ipNetToMediaPhysAddress" in line:
                        ip_match = re.search(r'\.(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}) =', line)
                        if ip_match:
                            ip = ip_match.group(1)
                            mac_raw = line.split('=')[1].strip().replace("STRING: ", "").replace("Hex-STRING: ", "").replace(" ", ":").lower()
                            if len(mac_raw) > 10: devices.append({"ip": ip, "mac": mac_raw})
        except Exception:
            pass
        return devices

    def get_native_arp(self):
        devices = []
        res = subprocess.run(['arp', '-a'], capture_output=True, text=True)
        for line in res.stdout.split('\n'):
            match = re.search(r'(\d+\.\d+\.\d+\.\d+).*?([0-9a-fA-F]{1,2}([:-][0-9a-fA-F]{1,2}){5})', line)
            if match:
                mac = ':'.join([i.zfill(2) for i in match.group(2).replace('-', ':').lower().split(':')])
                devices.append({"ip": match.group(1), "mac": mac})
        return list({d['ip']: d for d in devices}.values())

    def ping_sweep(self, target_ip):
        base_ip = target_ip.rsplit('.', 1)[0]
        def p(ip):
            arg = ['ping', '-n', '1', '-w', '200', ip] if platform.system().lower() == 'windows' else ['ping', '-c', '1', '-W', '200', ip]
            subprocess.run(arg, stdout=subprocess.DEVNULL)
        threads = [threading.Thread(target=p, args=(f"{base_ip}.{i}",)) for i in range(1, 255)]
        for t in threads: t.start()
        for t in threads: t.join()

    def run_engine(self):
        target, comm, client = self.entries["Target Router IP"].get(), self.entries["SNMP Community"].get(), self.entries["Client Name"].get()
        self.log(f"Initiating scan for {target}...")
        
        devices = self.get_snmp_arp(target, comm)
        method = "SNMP Deep Scan"

        if not devices:
            self.log("SNMP unavailable. Falling back to OS ARP scan...")
            method = "Active Scan (Ping Sweep + ARP)"
            self.ping_sweep(target)
            devices = self.get_native_arp()

        if not devices:
            self.log("Error: No devices found. Check connectivity.")
            self.start_btn.configure(state="normal", text="RUN SCAN")
            self.lbl_metric.configure(text="0")
            return

        self.log(f"Success! {len(devices)} assets identified.")
        self.lbl_metric.configure(text=str(len(devices)))
        self.generate_reports(client, target, devices, method)
        self.start_btn.configure(state="normal", text="RUN SCAN")

    def generate_reports(self, client, target, devices, method):
        path = get_desktop_path()
        os.makedirs(path, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # CSV 파일 생성 (제조사 복원)
        csv_file = os.path.join(path, f"Report_{client}_{ts}.csv")
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["Scan Time", "IP Address", "MAC Address", "Manufacturer", "Subnet", "Method"])
            for d in devices:
                subnet = d['ip'].rsplit('.', 1)[0] + ".X"
                vendor = self.resolve_vendor(d['mac']) # 제조사 추적
                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), d['ip'], d['mac'], vendor, subnet, method])
        
        self.log(f"CSV Report saved: Desktop/KINEZ_Reports")

        # HTML 도면 생성
        html_content = """
        <!DOCTYPE html><html><head><title>KINEZ Network Topology</title>
        <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
        <style type="text/css">
            body { background-color: #111827; color: #F3F4F6; font-family: 'Segoe UI', Tahoma, sans-serif; margin: 0; padding: 0; }
            #mynetwork { width: 100vw; height: 100vh; border: none; }
            #title { position: absolute; top: 20px; left: 20px; font-size: 24px; font-weight: bold; text-shadow: 2px 2px 4px #000; z-index: 10; }
        </style></head><body>
        <div id="title">SCANET PRO - """ + client + """</div>
        <div id="mynetwork"></div>
        <script type="text/javascript">
            var nodes = new vis.DataSet([ {id: 'Core', label: 'Gateway\\n(""" + target + """)', color: '#3B82F6', size: 45},
        """
        subnets = []
        for d in devices:
            subnet = d['ip'].rsplit('.', 1)[0] + ".X"
            if subnet not in subnets:
                html_content += f"{{id: '{subnet}', label: 'Subnet\\n{subnet}', color: '#F59E0B', size: 30}},\n"
                subnets.append(subnet)
            html_content += f"{{id: '{d['ip']}', label: '{d['ip']}', title: 'MAC: {d['mac']}', color: '#10B981', size: 20}},\n"
        
        html_content += "]); var edges = new vis.DataSet(["
        for s in subnets: html_content += f"{{from: 'Core', to: '{s}'}},\n"
        for d in devices:
            subnet_key = d['ip'].rsplit('.', 1)[0] + '.X'
            html_content += f"{{from: '{subnet_key}', to: '{d['ip']}'}},\n"

        html_content += """
            ]);
            var network = new vis.Network(document.getElementById('mynetwork'), {nodes: nodes, edges: edges}, {
                nodes: { shape: 'dot', font: { color: 'white' } },
                edges: { color: '#4B5563', width: 1.5 },
                physics: { barnesHut: { gravitationalConstant: -2000, centralGravity: 0.3, springLength: 95 } }
            });
        </script></body></html>
        """
        html_file = os.path.join(path, f"Map_{client}_{ts}.html")
        with open(html_file, 'w', encoding='utf-8') as f: f.write(html_content)
        self.log(f"Map generated. Opening browser...")
        webbrowser.open('file://' + os.path.realpath(html_file))

if __name__ == "__main__":
    app = ScanetProDashboard()
    app.mainloop()