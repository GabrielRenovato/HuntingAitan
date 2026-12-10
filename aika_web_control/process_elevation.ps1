# Confirma o token do processo, sem alterar permissões do Windows.
if (-not ('HuntingElevationProof' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class HuntingElevationProof {
    [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool GetTokenInformation(IntPtr token, int type, out int value, int size, out int needed);
    public static bool IsElevated(int pid) {
        IntPtr process=OpenProcess(0x1000,false,pid), token=IntPtr.Zero;
        if(process==IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        try {
            if(!OpenProcessToken(process,8,out token)) throw new Win32Exception(Marshal.GetLastWin32Error());
            int elevated, needed;
            if(!GetTokenInformation(token,20,out elevated,4,out needed)) throw new Win32Exception(Marshal.GetLastWin32Error());
            return elevated!=0;
        } finally { if(token!=IntPtr.Zero) CloseHandle(token); CloseHandle(process); }
    }
}
'@
}
