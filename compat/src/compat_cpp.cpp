/*
 * Linux compatibility layer (C++ side): CSlout, in-memory "registry".
 * Part of FxSound for Linux (AGPL-3.0-or-later).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <map>
#include <string>
#include <vector>

#include <sys/stat.h>
#include <unistd.h>
#include <wchar.h>
#include <cstdint>

#include "codedefs.h"
#include "pt_defs.h"
#include "slout.h"

int sloutDisplayFileAndLine(char *cp_filename, long lp_line_num)
{
    (void)cp_filename; (void)lp_line_num;
    return NOT_OKAY;
}

CSlout::CSlout()
{
    m_linenum = 1;
    m_msg[0] = 0;
    m_wcp_msg[0] = 0;
}

int CSlout::Display(int i_linenum, char *cp_msg) { (void)i_linenum; (void)cp_msg; return OKAY; }
int CSlout::Display_Wide(int i_linenum, wchar_t *wcp_msg) { (void)i_linenum; (void)wcp_msg; return OKAY; }

int CSlout::Error(int i_linetype, char *cp_msg)
{
    if (i_linetype == FIRST_LINE) { snprintf(m_msg, sizeof(m_msg), "Error: %s", cp_msg ? cp_msg : ""); m_linenum = 1; }
    else { snprintf(m_msg, sizeof(m_msg), "   %s", cp_msg ? cp_msg : ""); m_linenum++; }
    Display(m_linenum, m_msg);
    return OKAY;
}
int CSlout::Warning(int i_linetype, char *cp_msg)
{
    if (i_linetype == FIRST_LINE) { snprintf(m_msg, sizeof(m_msg), "Warning: %s", cp_msg ? cp_msg : ""); m_linenum = 1; }
    else { snprintf(m_msg, sizeof(m_msg), "   %s", cp_msg ? cp_msg : ""); m_linenum++; }
    Display(m_linenum, m_msg);
    return OKAY;
}
int CSlout::Message(int i_linetype, char *cp_msg)
{
    if (i_linetype == FIRST_LINE) m_linenum = 1; else m_linenum++;
    snprintf(m_msg, sizeof(m_msg), "%s", cp_msg ? cp_msg : "");
    Display(m_linenum, m_msg);
    return OKAY;
}
int CSlout::Error_Wide(int i_linetype, wchar_t *wcp_msg)
{
    if (i_linetype == FIRST_LINE) { swprintf(m_wcp_msg, 1024, L"Error: %s", wcp_msg); m_linenum = 1; }
    else { swprintf(m_wcp_msg, 1024, L"   %s", wcp_msg); m_linenum++; }
    Display_Wide(m_linenum, m_wcp_msg);
    return OKAY;
}
int CSlout::Warning_Wide(int i_linetype, wchar_t *wcp_msg)
{
    if (i_linetype == FIRST_LINE) { swprintf(m_wcp_msg, 1024, L"Warning: %s", wcp_msg); m_linenum = 1; }
    else { swprintf(m_wcp_msg, 1024, L"   %s", wcp_msg); m_linenum++; }
    Display_Wide(m_linenum, m_wcp_msg);
    return OKAY;
}
int CSlout::Message_Wide(int i_linetype, wchar_t *wcp_msg)
{
    if (i_linetype == FIRST_LINE) m_linenum = 1; else m_linenum++;
    swprintf(m_wcp_msg, 1024, L"%s", wcp_msg ? wcp_msg : L"");
    Display_Wide(m_linenum, m_wcp_msg);
    return OKAY;
}

/* ------------------------------------------------------------------ */
/* In-memory replacement for the Windows registry used by the DFX DSP. */
/* The DSP only stores its session/EQ defaults there; keeping values in  */
/* a process-local map is sufficient (the real settings live in our own  */
/* JSON/shm config).                                                      */
/* ------------------------------------------------------------------ */

#include "reg.h"

namespace {
std::map<std::wstring, std::wstring> &reg_store()
{
    static std::map<std::wstring, std::wstring> m;
    return m;
}
std::wstring key_path(int root, const wchar_t *key, const wchar_t *value)
{
    std::wstring k;
    k += (wchar_t)(L'0' + root);
    k += L'\\';
    if (key) k += key;
    if (value && *value) { k += L'\\'; k += value; }
    return k;
}
}

extern "C++" {
int regReadTopDir_Wide(wchar_t *buf, int n, int root, int what, CSlout *sl) { (void)root;(void)what;(void)sl; if (buf && n > 0) buf[0] = 0; return OKAY; }
int regReadRegisteredOwner(char *buf, int n) { if (buf && n > 0) buf[0] = 0; return OKAY; }
int regReadRegisteredOwner_Wide(wchar_t *buf, int n) { if (buf && n > 0) buf[0] = 0; return OKAY; }
int regRemoveKey(int root, char *key) { (void)root; (void)key; return OKAY; }
int regRemoveKey_Wide(int root, wchar_t *key) { (void)root; (void)key; return OKAY; }
int regCreateKey(int root, char *key, char *val)
{
    std::wstring k = key_path(root, nullptr, nullptr); (void)k;
    reg_store()[key_path(root, nullptr, nullptr) + L"\\" + (key ? L"" : L"")] = val ? L"" : L"";
    return OKAY;
}
int regCreateKey_Wide(int root, wchar_t *key, wchar_t *val)
{
    reg_store()[key_path(root, key, nullptr)] = val ? val : L"";
    return OKAY;
}
int regReadKey(int root, char *key, int *exists, char *val, unsigned long len)
{
    if (exists) *exists = 0;
    if (val && len) val[0] = 0;
    (void)root; (void)key;
    return OKAY;
}
int regReadKey_Wide(int root, wchar_t *key, int *exists, wchar_t *val, unsigned long len)
{
    std::wstring k = key_path(root, key, nullptr);
    auto it = reg_store().find(k);
    if (exists) *exists = (it != reg_store().end()) ? IS_TRUE : IS_FALSE;
    if (val && len) {
        if (it != reg_store().end()) {
            size_t n = it->second.size();
            if (n > len - 1) n = len - 1;
            wcsncpy(val, it->second.c_str(), n); val[n] = 0;
        } else val[0] = 0;
    }
    return OKAY;
}
int regCreateKeyTest_Wide(int root, wchar_t *key, wchar_t *val, int *exists) { (void)root;(void)key;(void)val; if (exists) *exists = 0; return OKAY; }
int regCreateKeyWithKeyname_Dword_Wide(int root, wchar_t *key, wchar_t *name, unsigned long v) { (void)root;(void)key;(void)name;(void)v; return OKAY; }
int regCreateKeyWithKeyname_String_Wide(int root, wchar_t *key, wchar_t *name, wchar_t *v) { (void)root;(void)key;(void)name;(void)v; return OKAY; }
int regReadKeyWithKeyname_String_Wide(int root, wchar_t *key, wchar_t *name, int *exists, wchar_t *val, unsigned long len) { (void)root;(void)key;(void)name; if (exists) *exists = 0; if (val && len) val[0] = 0; return OKAY; }
int regReadKeyWithKeyname_Dword_Wide(int root, wchar_t *key, wchar_t *name, int *exists, unsigned long *val) { (void)root;(void)key;(void)name; if (exists) *exists = 0; return OKAY; }
int regRecursiveDeleteFolder_Wide(int root, wchar_t *key) { (void)root;(void)key; return OKAY; }
}


/* Hardware (legacy DSP card) hooks: never used by the software DSP path. */
extern "C" {
int comHrdwrGetChar(int board, long *lp_val) { (void)board; if (lp_val) *lp_val = 0; return 1; }
int comHrdEepromReadUlong(unsigned short board, unsigned short addr, unsigned long *ulp) { (void)board;(void)addr; if (ulp) *ulp = 0; return 1; }
int comHrdEepromWriteUlong(unsigned short board, unsigned short addr, unsigned long uld) { (void)board;(void)addr;(void)uld; return 1; }
}


/* GUID helpers (Windows-like signatures: REFGUID is const GUID& in C++). */
int CoCreateGuid(GUID *g)
{
    if (!g) return -1;
    g->Data1 = 0x466e5358u; g->Data2 = 0x1; g->Data3 = 0x4;
    for (int i = 0; i < 8; i++) g->Data4[i] = (unsigned char)(0x10 + i);
    return 0;
}
int StringFromGUID2(const GUID &g, wchar_t *s, int cch)
{
    if (!s || cch < 40) return 0;
    fx_swprintf(s, (size_t)cch, L"{%08X-%04X-%04X-%02X%02X-%02X%02X%02X%02X%02X%02X}",
        g.Data1, g.Data2, g.Data3, g.Data4[0], g.Data4[1], g.Data4[2], g.Data4[3],
        g.Data4[4], g.Data4[5], g.Data4[6], g.Data4[7]);
    return 39;
}


/* PATH / FILE helpers normally supplied by audiopassthru's FILE module. */
int fileExist_Wide(wchar_t *path, int *ip_exists)
{
    if (!path) return NOT_OKAY;
    char tmp[2048];
    wcstombs(tmp, path, sizeof(tmp) - 1);
    tmp[sizeof(tmp) - 1] = 0;
    if (ip_exists) *ip_exists = (access(tmp, F_OK) == 0) ? IS_TRUE : IS_FALSE;
    return OKAY;
}
int fileGetModifiedDate_Wide(wchar_t *path, FILETIME *ft, CSlout *sl)
{
    (void)sl;
    char tmp[2048];
    struct stat st;
    if (ft) { ft->dwLowDateTime = 0; ft->dwHighDateTime = 0; }
    if (!path) return NOT_OKAY;
    wcstombs(tmp, path, sizeof(tmp) - 1);
    tmp[sizeof(tmp) - 1] = 0;
    if (stat(tmp, &st) != 0) return NOT_OKAY;
    if (ft) {
        uint64_t t = (uint64_t)st.st_mtime * 10000000ull + 116444736000000000ull;
        ft->dwLowDateTime = (uint32_t)(t & 0xffffffffu);
        ft->dwHighDateTime = (uint32_t)(t >> 32);
    }
    return OKAY;
}
int fileSplitFullpath_Wide(wchar_t *full, wchar_t *drive, wchar_t *rest, CSlout *sl)
{
    (void)drive;
    if (!full) return NOT_OKAY;
    const wchar_t *slash = wcsrchr(full, L'/');
    if (!slash) slash = wcsrchr(full, L'\\');
    if (rest) wcscpy(rest, slash ? slash + 1 : full);
    (void)sl;
    return OKAY;
}
int mryFreeUpStringArray_Wide(wchar_t ***arr, int n)
{
    if (!arr || !*arr) return OKAY;
    for (int i = 0; i < n; i++) free((*arr)[i]);
    free(*arr);
    *arr = NULL;
    return OKAY;
}
