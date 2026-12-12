"""Bound an owned Windows process tree; never terminate by process name.

Start suspended, attach to a private non-breakaway Job, then resume. Closing the
job terminates descendants (including Docker CLI plugins), not the Docker daemon.
No stdout/stderr or environment values are captured or written to disk.
"""
import ctypes
from ctypes import wintypes as W
import os
import subprocess
import time


class ProcessTreeTimeout(TimeoutError):
    pass


def run_in_job(command, *, timeout, cwd):
    if os.name != 'nt' or timeout <= 0:
        raise ValueError('Windows and a positive timeout are required')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    size_t = ctypes.c_size_t

    class BasicLimit(ctypes.Structure):
        _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                    ('flags', W.DWORD), ('min_ws', size_t), ('max_ws', size_t),
                    ('active_limit', W.DWORD), ('affinity', size_t),
                    ('priority', W.DWORD), ('scheduling', W.DWORD)]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]

    class ExtendedLimit(ctypes.Structure):
        _fields_ = [('basic', BasicLimit), ('io', IoCounters),
                    ('process_memory', size_t), ('job_memory', size_t),
                    ('peak_process', size_t), ('peak_job', size_t)]

    class Accounting(ctypes.Structure):
        _fields_ = [(name, ctypes.c_longlong) for name in
                    ('user','kernel','period_user','period_kernel')] + [
                    (name, W.DWORD) for name in ('faults','total','active','terminated')]

    class ThreadEntry(ctypes.Structure):
        _fields_ = [('size', W.DWORD), ('usage', W.DWORD), ('thread_id', W.DWORD),
                    ('owner_pid', W.DWORD), ('base_priority', W.LONG),
                    ('delta_priority', W.LONG), ('flags', W.DWORD)]

    signatures = {
        'CreateJobObjectW': ([W.LPVOID, W.LPCWSTR], W.HANDLE),
        'SetInformationJobObject': ([W.HANDLE, ctypes.c_int, W.LPVOID, W.DWORD], W.BOOL),
        'AssignProcessToJobObject': ([W.HANDLE, W.HANDLE], W.BOOL),
        'TerminateJobObject': ([W.HANDLE, W.UINT], W.BOOL),
        'QueryInformationJobObject': ([W.HANDLE, ctypes.c_int, W.LPVOID, W.DWORD, W.LPVOID], W.BOOL),
        'OpenProcess': ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
        'CreateToolhelp32Snapshot': ([W.DWORD, W.DWORD], W.HANDLE),
        'Thread32First': ([W.HANDLE, ctypes.POINTER(ThreadEntry)], W.BOOL),
        'Thread32Next': ([W.HANDLE, ctypes.POINTER(ThreadEntry)], W.BOOL),
        'OpenThread': ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
        'ResumeThread': ([W.HANDLE], W.DWORD),
        'CloseHandle': ([W.HANDLE], W.BOOL),
    }
    for name, (args, result) in signatures.items():
        getattr(kernel, name).argtypes = args
        getattr(kernel, name).restype = result

    def checked(value):
        if not value:
            raise ctypes.WinError(ctypes.get_last_error())
        return value

    job = checked(kernel.CreateJobObjectW(None, None))
    process = None
    start = time.monotonic()
    try:
        limits = ExtendedLimit()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; no breakaway
        checked(kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x4 | subprocess.CREATE_NO_WINDOW)  # CREATE_SUSPENDED
        handle = checked(kernel.OpenProcess(0x100 | 0x1, False, process.pid))
        try:
            checked(kernel.AssignProcessToJobObject(job, handle))
        finally:
            kernel.CloseHandle(handle)
        snapshot = kernel.CreateToolhelp32Snapshot(0x4, 0)  # TH32CS_SNAPTHREAD
        if snapshot == W.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = ThreadEntry()
            entry.size = ctypes.sizeof(entry)
            found = kernel.Thread32First(snapshot, ctypes.byref(entry))
            resumed = False
            while found:
                if entry.owner_pid == process.pid:
                    thread = checked(kernel.OpenThread(0x2, False, entry.thread_id))
                    try:
                        if kernel.ResumeThread(thread) != 1:
                            raise RuntimeError('Unexpected owned thread suspend count')
                        resumed = True
                    finally:
                        kernel.CloseHandle(thread)
                    break
                found = kernel.Thread32Next(snapshot, ctypes.byref(entry))
            if not resumed:
                raise RuntimeError('Owned suspended thread not found')
        finally:
            kernel.CloseHandle(snapshot)
        try:
            code = process.wait(timeout=max(0.001, timeout-(time.monotonic()-start)))
        except subprocess.TimeoutExpired:
            checked(kernel.TerminateJobObject(job, 124))
            process.wait(timeout=5)
            deadline = time.monotonic()+5
            while True:
                accounting = Accounting()
                checked(kernel.QueryInformationJobObject(job, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None))
                if accounting.active == 0:
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError('Owned process tree termination could not be verified')
                time.sleep(0.02)
            raise ProcessTreeTimeout('Owned diagnostic process tree timed out and terminated') from None
        return code, process.pid, round((time.monotonic()-start)*1000)
    finally:
        # Even a successful parent must not leave orphan CLI children running.
        kernel.CloseHandle(job)
        if process is not None and process.poll() is None:
            process.kill()  # exact Popen child only, including pre-assignment errors
            process.wait(timeout=5)
