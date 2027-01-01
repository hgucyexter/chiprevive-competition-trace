/* ChipRevive native launcher: starts the real Python GUI and waits for it to exit.

   Python 解释器探测顺序（开源版，不再硬编码本机路径）：
     1) 环境变量 CHIPREVIVE_PYTHON —— 用户显式指定解释器；
     2) %LOCALAPPDATA%\Programs\Python\Python3xx\pythonw.exe（312/311/313/310）；
     3) 同上目录的 python.exe；
     4) PATH 中的 pythonw.exe / python.exe（SearchPathW）。
   说明：桌面 GUI 需要 tkinter；精简版 Python（无 tkinter）会启动失败，请安装
   官方 CPython（3.10–3.13 任一含 tkinter 版本）或用 CHIPREVIVE_PYTHON 指定。 */
#include <windows.h>
#include <wchar.h>
#include <stdio.h>

static int file_exists(const wchar_t *p) {
    return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES;
}

static void try_candidate(const wchar_t *localappdata, const wchar_t *ver,
                          const wchar_t *exe, wchar_t *found, DWORD cch, int *ok) {
    wchar_t buf[MAX_PATH];
    if (*ok) return;
    if (swprintf(buf, MAX_PATH, L"%ls\\Programs\\Python\\%ls\\%ls",
                 localappdata, ver, exe) <= 0) return;
    if (file_exists(buf)) {
        lstrcpynW(found, buf, (int)cch);
        *ok = 1;
    }
}

static int find_python(wchar_t *out, DWORD cch) {
    wchar_t buf[MAX_PATH];
    wchar_t localappdata[MAX_PATH];
    DWORD n;
    static const wchar_t *vers[] = {
        L"Python312", L"Python311", L"Python313", L"Python310"
    };
    int i, ok = 0;

    n = GetEnvironmentVariableW(L"CHIPREVIVE_PYTHON", buf, MAX_PATH);
    if (n > 0 && n < MAX_PATH && file_exists(buf)) {
        lstrcpynW(out, buf, (int)cch);
        return 1;
    }

    n = GetEnvironmentVariableW(L"LOCALAPPDATA", localappdata, MAX_PATH);
    if (n > 0 && n < MAX_PATH) {
        for (i = 0; i < 4 && !ok; i++)
            try_candidate(localappdata, vers[i], L"pythonw.exe", out, cch, &ok);
        for (i = 0; i < 4 && !ok; i++)
            try_candidate(localappdata, vers[i], L"python.exe", out, cch, &ok);
    }
    if (ok) return 1;

    if (SearchPathW(NULL, L"pythonw.exe", NULL, (DWORD)cch, out, NULL)) return 1;
    if (SearchPathW(NULL, L"python.exe", NULL, (DWORD)cch, out, NULL)) return 1;
    return 0;
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, PWSTR lpCmdLine, int nCmdShow) {
    (void)hInst; (void)hPrev; (void)lpCmdLine; (void)nCmdShow;
    wchar_t py[MAX_PATH];
    wchar_t exe_dir[MAX_PATH];
    wchar_t script[MAX_PATH];
    wchar_t cwd[MAX_PATH];
    wchar_t cmd[2048];
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    DWORD n;

    n = GetModuleFileNameW(NULL, exe_dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        MessageBoxW(NULL, L"无法定位启动器自身路径。", L"ChipRevive", MB_ICONERROR);
        return 3;
    }
    /* exe 所在目录 = 应用根目录（ChipRevive.exe 与 app/ 同层级，可整目录拷贝部署） */
    {
        wchar_t *slash = wcsrchr(exe_dir, L'\\');
        if (slash) *slash = L'\0';
    }
    if (swprintf(script, MAX_PATH, L"%ls\\app\\gui.py", exe_dir) <= 0 ||
        !file_exists(script)) {
        MessageBoxW(NULL,
                    L"未找到 app\\gui.py：请保持 ChipRevive.exe 与 app/ 目录在同一层级。",
                    L"ChipRevive", MB_ICONERROR);
        return 3;
    }
    lstrcpynW(cwd, exe_dir, MAX_PATH);

    if (!find_python(py, MAX_PATH)) {
        MessageBoxW(NULL,
                    L"未找到 Python（需含 tkinter，3.10–3.13）。\n"
                    L"请安装官方 CPython，或设置环境变量 CHIPREVIVE_PYTHON 指向 pythonw.exe。",
                    L"ChipRevive", MB_ICONERROR);
        return 1;
    }

    if (swprintf(cmd, 2048, L"\"%ls\" \"%ls\"", py, script) <= 0) {
        MessageBoxW(NULL, L"启动命令构造失败。", L"ChipRevive", MB_ICONERROR);
        return 2;
    }
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_SHOWNORMAL;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0,
                        NULL, cwd, &si, &pi)) {
        DWORD err = GetLastError();
        wchar_t msg[256];
        swprintf(msg, 256, L"启动失败，Win32 错误码 %lu", err);
        MessageBoxW(NULL, msg, L"ChipRevive", MB_ICONERROR);
        return 2;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    {
        DWORD code = 0;
        GetExitCodeProcess(pi.hProcess, &code);
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
        return (int)code;
    }
}
