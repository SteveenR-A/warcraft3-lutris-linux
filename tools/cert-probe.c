typedef unsigned int DWORD;
typedef unsigned long long QWORD;
typedef void *HANDLE;
__declspec(dllimport) int __stdcall CertCreateCertificateChainEngine(void *, HANDLE *);
__declspec(dllimport) void __stdcall CertFreeCertificateChainEngine(HANDLE);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall SetLastError(DWORD);
__declspec(dllimport) HANDLE __stdcall GetStdHandle(DWORD);
__declspec(dllimport) int __stdcall WriteFile(HANDLE, const void *, DWORD, DWORD *, void *);
__declspec(dllimport) void __stdcall ExitProcess(DWORD);

static QWORD config[12];
static const DWORD sizes[] = {64, 80, 88, 96};

static void output(const char *s) {
    DWORD n = 0, len = 0;
    while (s[len]) len++;
    WriteFile(GetStdHandle((DWORD)-11), s, len, &n, 0);
}

void mainCRTStartup(void) {
    int failures = 0;
    for (int i = 0; i < 4; i++) {
        HANDLE engine = 0;
        config[0] = sizes[i];
        SetLastError(0);
        int ok = CertCreateCertificateChainEngine(config, &engine);
        DWORD error = GetLastError();
        output(i == 0 ? "64" : i == 1 ? "80" : i == 2 ? "88" : "96");
        output(ok ? " accepted\n" : error == 0x80070057 ? " rejected E_INVALIDARG\n" : " rejected other\n");
        if (engine) CertFreeCertificateChainEngine(engine);
        if ((i < 3 && !ok) || (i == 3 && (ok || error != 0x80070057))) failures++;
    }
    ExitProcess(failures);
}
