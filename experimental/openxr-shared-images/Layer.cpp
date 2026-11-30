// SPDX-License-Identifier: GPL-3.0-only
// Private TTWVR D3D11/OpenXR shared-image compatibility prototype.
#include <d3d11_4.h>
#include <windows.h>
#include <wrl/client.h>
#define XR_USE_PLATFORM_WIN32
#define XR_USE_GRAPHICS_API_D3D11
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <deque>
#include <map>
#include <memory>
#include <mutex>
#include <openxr.h>
#include <openxr_loader_negotiation.h>
#include <openxr_platform.h>
#include <vector>
using Microsoft::WRL::ComPtr;
namespace {
HMODULE module;
std::mutex registry, logMutex;
void log(const char *fmt, ...) {
  std::lock_guard<std::mutex> guard(logMutex);
  char path[MAX_PATH] = {};
  const DWORD length = GetModuleFileNameA(module, path, MAX_PATH);
  if (!length || length >= MAX_PATH)
    return;
  char *slash = strrchr(path, '\\');
  if (!slash ||
      size_t(slash + 1 - path) + sizeof("SharedImages.log") > sizeof(path))
    return;
  strcpy(slash + 1, "SharedImages.log");
  FILE *f = fopen(path, "a");
  if (!f)
    return;
  fprintf(f, "%llu pid=%lu ", GetTickCount64(), GetCurrentProcessId());
  va_list args;
  va_start(args, fmt);
  vfprintf(f, fmt, args);
  va_end(args);
  fputc('\n', f);
  fclose(f);
}
struct Instance {
  PFN_xrGetInstanceProcAddr get;
  PFN_xrDestroyInstance destroy;
  PFN_xrCreateSession createSession;
  PFN_xrDestroySession destroySession;
  PFN_xrCreateSwapchain createSwapchain;
  PFN_xrDestroySwapchain destroySwapchain;
  PFN_xrEnumerateSwapchainImages enumerate;
  PFN_xrAcquireSwapchainImage acquire;
  PFN_xrWaitSwapchainImage wait;
  PFN_xrReleaseSwapchainImage release;
  bool active = false;
};
struct Session {
  std::shared_ptr<Instance> i;
  ComPtr<ID3D11Device> device;
  ComPtr<ID3D11DeviceContext> context;
  ComPtr<ID3D11Multithread> protection;
};
struct Pending {
  uint32_t index;
  bool waited = false;
};
struct Chain {
  std::shared_ptr<Session> s;
  XrSwapchainCreateInfo info{};
  std::mutex mutex;
  bool initialized = false, proxy = false, extended = false;
  uint64_t copies = 0;
  std::vector<ID3D11Texture2D *> real;
  std::vector<ComPtr<ID3D11Texture2D>> shared;
  std::deque<Pending> pending;
};
std::map<XrInstance, std::shared_ptr<Instance>> instances;
std::map<XrSession, std::shared_ptr<Session>> sessions;
std::map<XrSwapchain, std::shared_ptr<Chain>> chains;
template <class M, class K> typename M::mapped_type lookup(M &m, K k) {
  std::lock_guard<std::mutex> g(registry);
  auto p = m.find(k);
  return p == m.end() ? nullptr : p->second;
}
XrResult XRAPI_CALL DestroyInstance(XrInstance h) {
  auto i = lookup(instances, h);
  if (!i)
    return XR_ERROR_HANDLE_INVALID;
  auto r = i->destroy(h);
  if (XR_SUCCEEDED(r)) {
    std::lock_guard<std::mutex> g(registry);
    for (auto c = chains.begin(); c != chains.end();)
      if (c->second->s->i == i)
        c = chains.erase(c);
      else
        ++c;
    for (auto s = sessions.begin(); s != sessions.end();)
      if (s->second->i == i)
        s = sessions.erase(s);
      else
        ++s;
    instances.erase(h);
  }
  return r;
}
XrResult XRAPI_CALL CreateSession(XrInstance h, const XrSessionCreateInfo *info,
                                  XrSession *out) {
  auto i = lookup(instances, h);
  if (!i)
    return XR_ERROR_HANDLE_INVALID;
  auto r = i->createSession(h, info, out);
  if (XR_FAILED(r))
    return r;
  auto s = std::make_shared<Session>();
  s->i = i;
  for (auto n = reinterpret_cast<const XrBaseInStructure *>(info->next); n;
       n = n->next)
    if (n->type == XR_TYPE_GRAPHICS_BINDING_D3D11_KHR) {
      s->device =
          reinterpret_cast<const XrGraphicsBindingD3D11KHR *>(n)->device;
      break;
    }
  if (s->device) {
    s->device->GetImmediateContext(s->context.GetAddressOf());
    s->context.As(&s->protection);
  }
  log("session D3D11=%d", bool(s->device));
  {
    std::lock_guard<std::mutex> g(registry);
    sessions[*out] = s;
  }
  return r;
}
XrResult XRAPI_CALL DestroySession(XrSession h) {
  auto s = lookup(sessions, h);
  if (!s)
    return XR_ERROR_HANDLE_INVALID;
  auto r = s->i->destroySession(h);
  if (XR_SUCCEEDED(r)) {
    std::lock_guard<std::mutex> g(registry);
    for (auto c = chains.begin(); c != chains.end();)
      if (c->second->s == s)
        c = chains.erase(c);
      else
        ++c;
    sessions.erase(h);
  }
  return r;
}
XrResult XRAPI_CALL CreateSwapchain(XrSession h,
                                    const XrSwapchainCreateInfo *info,
                                    XrSwapchain *out) {
  auto s = lookup(sessions, h);
  if (!s)
    return XR_ERROR_HANDLE_INVALID;
  auto r = s->i->createSwapchain(h, info, out);
  if (XR_SUCCEEDED(r)) {
    auto c = std::make_shared<Chain>();
    c->s = s;
    c->info = *info;
    c->extended = info->next != nullptr;
    c->info.next = nullptr;
    std::lock_guard<std::mutex> g(registry);
    chains[*out] = c;
  }
  return r;
}
XrResult XRAPI_CALL DestroySwapchain(XrSwapchain h) {
  auto c = lookup(chains, h);
  if (!c)
    return XR_ERROR_HANDLE_INVALID;
  auto r = c->s->i->destroySwapchain(h);
  if (XR_SUCCEEDED(r)) {
    log("destroy chain=%llx copies=%llu", (unsigned long long)h, c->copies);
    std::lock_guard<std::mutex> g(registry);
    chains.erase(h);
  }
  return r;
}
void prepare(Chain &c, uint32_t n, XrSwapchainImageD3D11KHR *images) {
  c.initialized = true;
  auto &s = *c.s;
  if (!s.device || c.extended || c.info.createFlags ||
      !(c.info.usageFlags & XR_SWAPCHAIN_USAGE_COLOR_ATTACHMENT_BIT) ||
      c.info.sampleCount != 1 || c.info.arraySize != 1 ||
      c.info.faceCount != 1 || c.info.mipCount != 1)
    return;
  std::vector<ComPtr<ID3D11Texture2D>> shared;
  std::vector<ID3D11Texture2D *> real;
  for (uint32_t k = 0; k < n; k++) {
    if (images[k].type != XR_TYPE_SWAPCHAIN_IMAGE_D3D11_KHR || images[k].next ||
        !images[k].texture)
      return;
    D3D11_TEXTURE2D_DESC d{};
    images[k].texture->GetDesc(&d);
    if (d.SampleDesc.Count != 1 || d.ArraySize != 1 || d.MipLevels != 1)
      return;
    d.Usage = D3D11_USAGE_DEFAULT;
    d.CPUAccessFlags = 0;
    d.MiscFlags = D3D11_RESOURCE_MISC_SHARED;
    d.BindFlags |= D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
    ComPtr<ID3D11Texture2D> t;
    HRESULT hr = s.device->CreateTexture2D(&d, nullptr, t.GetAddressOf());
    if (FAILED(hr)) {
      log("bypass create_shared hr=%08lx", hr);
      return;
    }
    ComPtr<IDXGIResource> resource;
    HANDLE handle = nullptr;
    hr = t.As(&resource);
    if (SUCCEEDED(hr))
      hr = resource->GetSharedHandle(&handle);
    if (FAILED(hr) || !handle) {
      log("bypass shared_handle hr=%08lx", hr);
      return;
    }
    // KMT shared handles are owned by the texture, never CloseHandle them.
    real.push_back(images[k].texture);
    shared.push_back(std::move(t));
  }
  c.real = std::move(real);
  c.shared = std::move(shared);
  c.proxy = true;
  log("shared_images_ready count=%u size=%ux%u format=%lld GPU_copy_only=1", n,
      c.info.width, c.info.height, (long long)c.info.format);
}
XrResult XRAPI_CALL Enumerate(XrSwapchain h, uint32_t cap, uint32_t *count,
                              XrSwapchainImageBaseHeader *images) {
  auto c = lookup(chains, h);
  if (!c)
    return XR_ERROR_HANDLE_INVALID;
  // Proton's bridge copies its internal uninitialized type/next fields over
  // caller headers. Validate caller-selected types before forwarding, and
  // restore those headers afterward; never follow the overwritten next pointer.
  bool typed = c->s->device && images && cap;
  auto arr = reinterpret_cast<XrSwapchainImageD3D11KHR *>(images);
  if (typed)
    for (uint32_t k = 0; k < cap; k++)
      if (arr[k].type != XR_TYPE_SWAPCHAIN_IMAGE_D3D11_KHR || arr[k].next) {
        typed = false;
        break;
      }
  auto r = c->s->i->enumerate(h, cap, count, images);
  if (r != XR_SUCCESS || !images || !count || !cap || cap < *count || !typed)
    return r;
  for (uint32_t k = 0; k < *count; k++) {
    arr[k].type = XR_TYPE_SWAPCHAIN_IMAGE_D3D11_KHR;
    arr[k].next = nullptr;
  }
  std::lock_guard<std::mutex> g(c->mutex);
  if (!c->initialized) {
    try {
      prepare(*c, *count, arr);
    } catch (...) {
      c->initialized = true;
      log("bypass allocation_exception");
    }
  }
  if (c->proxy) {
    if (*count != c->shared.size()) {
      log("error image_count_changed");
      return XR_ERROR_RUNTIME_FAILURE;
    }
    for (uint32_t k = 0; k < *count; k++)
      arr[k].texture = c->shared[k].Get();
  }
  return r;
}
XrResult XRAPI_CALL Acquire(XrSwapchain h,
                            const XrSwapchainImageAcquireInfo *info,
                            uint32_t *index) {
  auto c = lookup(chains, h);
  if (!c)
    return XR_ERROR_HANDLE_INVALID;
  auto r = c->s->i->acquire(h, info, index);
  if (r == XR_SUCCESS && c->proxy) {
    std::lock_guard<std::mutex> g(c->mutex);
    c->pending.push_back({*index, false});
  }
  return r;
}
XrResult XRAPI_CALL Wait(XrSwapchain h, const XrSwapchainImageWaitInfo *info) {
  auto c = lookup(chains, h);
  if (!c)
    return XR_ERROR_HANDLE_INVALID;
  auto r = c->s->i->wait(h, info);
  if (r == XR_SUCCESS && c->proxy) {
    std::lock_guard<std::mutex> g(c->mutex);
    auto p = std::find_if(c->pending.begin(), c->pending.end(),
                          [](auto &v) { return !v.waited; });
    if (p != c->pending.end())
      p->waited = true;
    else {
      log("error wait_without_acquire");
      return XR_ERROR_CALL_ORDER_INVALID;
    }
  }
  return r;
}
XrResult XRAPI_CALL Release(XrSwapchain h,
                            const XrSwapchainImageReleaseInfo *info) {
  auto c = lookup(chains, h);
  if (!c)
    return XR_ERROR_HANDLE_INVALID;
  if (!c->proxy)
    return c->s->i->release(h, info);
  std::lock_guard<std::mutex> g(c->mutex);
  if (c->pending.empty() || !c->pending.front().waited)
    return XR_ERROR_CALL_ORDER_INVALID;
  auto k = c->pending.front().index;
  if (k >= c->shared.size())
    return XR_ERROR_RUNTIME_FAILURE;
  auto &s = *c->s;
  if (s.protection)
    s.protection->Enter();
  // Both resources are GPU-local. Copy only while the real runtime image is
  // owned. No pipeline bindings, viewport, shaders, or other graphics state are
  // changed.
  s.context->CopyResource(c->real[k], c->shared[k].Get());
  s.context->Flush();
  if (s.protection)
    s.protection->Leave();
  auto r = s.i->release(h, info);
  if (XR_SUCCEEDED(r)) {
    c->pending.pop_front();
    ++c->copies;
    if (c->copies == 1 || c->copies % 600 == 0)
      log("copied chain=%llx index=%u count=%llu", (unsigned long long)h, k,
          c->copies);
  }
  return r;
}
XrResult XRAPI_CALL GetProc(XrInstance h, const char *name,
                            PFN_xrVoidFunction *out) {
  auto i = lookup(instances, h);
  if (!i)
    return XR_ERROR_HANDLE_INVALID;
  if (!name || !out)
    return XR_ERROR_VALIDATION_FAILURE;
#define HOOK(n, f)                                                             \
  if (!strcmp(name, n)) {                                                      \
    *out = reinterpret_cast<PFN_xrVoidFunction>(f);                            \
    return XR_SUCCESS;                                                         \
  }
  HOOK("xrGetInstanceProcAddr", GetProc);
  if (i->destroy) {
    HOOK("xrDestroyInstance", DestroyInstance);
  }
  if (i->active) {
    HOOK("xrCreateSession", CreateSession);
    HOOK("xrDestroySession", DestroySession);
    HOOK("xrCreateSwapchain", CreateSwapchain);
    HOOK("xrDestroySwapchain", DestroySwapchain);
    HOOK("xrEnumerateSwapchainImages", Enumerate);
    HOOK("xrAcquireSwapchainImage", Acquire);
    HOOK("xrWaitSwapchainImage", Wait);
    HOOK("xrReleaseSwapchainImage", Release);
  }
#undef HOOK
  return i->get(h, name, out);
}
XrResult XRAPI_CALL CreateInstance(const XrInstanceCreateInfo *info,
                                   const XrApiLayerCreateInfo *layer,
                                   XrInstance *out) {
  if (!layer || !layer->nextInfo || !out ||
      !layer->nextInfo->nextCreateApiLayerInstance ||
      !layer->nextInfo->nextGetInstanceProcAddr)
    return XR_ERROR_INITIALIZATION_FAILED;
  auto next = *layer;
  next.nextInfo = layer->nextInfo->next;
  auto r = layer->nextInfo->nextCreateApiLayerInstance(info, &next, out);
  if (XR_FAILED(r))
    return r;
  auto i = std::make_shared<Instance>();
  i->get = layer->nextInfo->nextGetInstanceProcAddr;
#define RESOLVE(api, member)                                                   \
  i->get(*out, api, reinterpret_cast<PFN_xrVoidFunction *>(&i->member))
  RESOLVE("xrDestroyInstance", destroy);
  RESOLVE("xrCreateSession", createSession);
  RESOLVE("xrDestroySession", destroySession);
  RESOLVE("xrCreateSwapchain", createSwapchain);
  RESOLVE("xrDestroySwapchain", destroySwapchain);
  RESOLVE("xrEnumerateSwapchainImages", enumerate);
  RESOLVE("xrAcquireSwapchainImage", acquire);
  RESOLVE("xrWaitSwapchainImage", wait);
  RESOLVE("xrReleaseSwapchainImage", release);
#undef RESOLVE
  char exe[MAX_PATH] = {}, enabled[8] = {};
  const DWORD exeLength = GetModuleFileNameA(nullptr, exe, MAX_PATH);
  if (exeLength >= MAX_PATH)
    exe[0] = 0;
  const char *file = strrchr(exe, '\\');
  file = file ? file + 1 : exe;
  i->active = !_stricmp(file, "FalloutNV.exe") &&
              GetEnvironmentVariableA("TTWVR_SHARED_IMAGES", enabled,
                                      sizeof(enabled)) == 1 &&
              !strcmp(enabled, "1") && i->destroy && i->createSession &&
              i->destroySession && i->createSwapchain && i->destroySwapchain &&
              i->enumerate && i->acquire && i->wait && i->release;
  log("prototype active=%d", i->active);
  {
    std::lock_guard<std::mutex> g(registry);
    instances[*out] = i;
  }
  return r;
}
} // namespace
extern "C" __declspec(dllexport) XrResult XRAPI_CALL
xrNegotiateLoaderApiLayerInterface(const XrNegotiateLoaderInfo *loader,
                                   const char *,
                                   XrNegotiateApiLayerRequest *request) {
  if (!loader || !request ||
      loader->structType != XR_LOADER_INTERFACE_STRUCT_LOADER_INFO ||
      loader->structSize != sizeof(*loader) ||
      loader->structVersion != XR_LOADER_INFO_STRUCT_VERSION ||
      request->structType != XR_LOADER_INTERFACE_STRUCT_API_LAYER_REQUEST ||
      request->structSize != sizeof(*request) ||
      request->structVersion != XR_API_LAYER_INFO_STRUCT_VERSION ||
      loader->minInterfaceVersion > XR_CURRENT_LOADER_API_LAYER_VERSION ||
      loader->maxInterfaceVersion < XR_CURRENT_LOADER_API_LAYER_VERSION)
    return XR_ERROR_INITIALIZATION_FAILED;
  auto version =
      std::min<XrVersion>(XR_CURRENT_API_VERSION, loader->maxApiVersion);
  if (version < loader->minApiVersion)
    return XR_ERROR_INITIALIZATION_FAILED;
  request->layerInterfaceVersion = XR_CURRENT_LOADER_API_LAYER_VERSION;
  request->layerApiVersion = version;
  request->getInstanceProcAddr = GetProc;
  request->createApiLayerInstance = CreateInstance;
  return XR_SUCCESS;
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID) {
  if (reason == DLL_PROCESS_ATTACH) {
    module = h;
    DisableThreadLibraryCalls(h);
  }
  return TRUE;
}
