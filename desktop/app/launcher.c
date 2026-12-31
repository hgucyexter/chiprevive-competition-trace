/* ChipRevive native launcher: starts the real Python GUI and waits for it to exit. */
#include <windows.h>
#include <wchar.h>
#include <stdio.h>

static int file_exists(const wchar_t *p) {
    return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES;
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, PWSTR lpCmdLine, int nCmdShow) {
    (void)hInst; (void)hPrev; (void)lpCmdLine; (void)nCmdShow;
    const wchar_t *py = L"C:\\Users\\11628\\AppData\\Local\\Programs\\Python\\Python312\\pythonw.exe";
    const wchar_t *py_fallback = L"C:\\Users\\11628\\AppData\\Local\\Programs\\Python\\Python312\\python.exe";
    const wchar_t *script = L"D:\\ChipRevive\\app\\gui.py";
    const wchar_t *cwd = L"D:\\ChipRevive";
    if (!file_exists(py)) py = py_fallback;
    if (!file_exists(py)) {
        MessageBoxW(NULL, L"未找到 Python 3.12（含 tkinter），无法启动 ChipRevive。",
                    L"ChipRevive", MB_ICONERROR);
        return 1;
    }
    wchar_t cmd[1024];
    swprintf(cmd, 1024, L"\"%ls\" \"%ls\"", py, script);
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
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
    DWORD code = 0;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)code;
}
