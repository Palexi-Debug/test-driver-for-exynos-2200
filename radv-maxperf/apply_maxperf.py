#!/usr/bin/env python3
"""Wendet die Max-Perf-Aenderungen auf den RADV-Xclipse-Quellcode (Commit cc87fdf) an.
Bricht ab, wenn eine Stelle nicht gefunden wird (damit nie ein stiller Build ohne Aenderung entsteht)."""
import sys, pathlib

root = pathlib.Path(sys.argv[1])

def patch(rel, old, new, count=1):
    p = root / rel
    s = p.read_text()
    if s.count(old) != count:
        sys.exit(f"FEHLER: {rel}: erwartet {count}x, gefunden {s.count(old)}x:\n  {old}")
    p.write_text(s.replace(old, new))
    print("OK", rel)

# 1) Submit-Pacing der Xclipse 920 standardmaessig AUS (Property/Env koennen es weiter ueberschreiben).
patch("src/amd/vulkan/winsys/amdgpu/radv_amdgpu_cs.c",
      '(__system_property_get("debug.radv_xclipse_pace", v) > 0 ? atoi(v) : 1);',
      '(__system_property_get("debug.radv_xclipse_pace", v) > 0 ? atoi(v) : 0);')
patch("src/amd/vulkan/winsys/amdgpu/radv_amdgpu_cs.c",
      "      pace = e ? atoi(e) : 1;\n",
      "      pace = e ? atoi(e) : 0;\n")

# 1b) GPU-Last senken: Anisotropie begrenzen (Standard 2x) und optionaler Mip-Bias.
#     Aenderbar ohne Neubau: RADV_XCLIPSE_ANISO / debug.radv_xclipse_aniso (-1 = Spiel entscheidet, 0 = aus, N = Obergrenze)
#     und RADV_XCLIPSE_LODBIAS / debug.radv_xclipse_lodbias (z.B. 0.5; Standard 0).
patch("src/amd/vulkan/radv_sampler.c",
      '#include "vk_log.h"\n',
      '''#include "vk_log.h"

#include <stdlib.h>
#ifdef __ANDROID__
#include <sys/system_properties.h>
#endif
''')
patch("src/amd/vulkan/radv_sampler.c",
      """static uint32_t
radv_get_max_anisotropy(const struct radv_compiler_info *compiler_info, const struct vk_sampler_state *sampler_state)
{
   if (compiler_info->key.force_aniso >= 0)
      return compiler_info->key.force_aniso;

   if (sampler_state->anisotropy_enable && sampler_state->max_anisotropy > 1.0f)
      return (uint32_t)sampler_state->max_anisotropy;

   return 0;
}
""",
      '''/* Xclipse MaxPerf: Env/Property lesen (einmal, gecacht). */
static const char *
radv_xclipse_sampler_knob(const char *env, const char *prop, char *buf)
{
   const char *e = getenv(env);
   if (e && *e)
      return e;
#ifdef __ANDROID__
   if (__system_property_get(prop, buf) > 0)
      return buf;
#else
   (void)prop;
   (void)buf;
#endif
   return NULL;
}

static int
radv_xclipse_aniso_cap(void)
{
   static int cap = -2;
   if (cap == -2) {
      char buf[PROP_VALUE_MAX] = {0};
      const char *e = radv_xclipse_sampler_knob("RADV_XCLIPSE_ANISO", "debug.radv_xclipse_aniso", buf);
      cap = e ? atoi(e) : 2;
   }
   return cap;
}

static float
radv_xclipse_lod_bias(void)
{
   static float bias = -1000.0f;
   if (bias == -1000.0f) {
      char buf[PROP_VALUE_MAX] = {0};
      const char *e = radv_xclipse_sampler_knob("RADV_XCLIPSE_LODBIAS", "debug.radv_xclipse_lodbias", buf);
      bias = e ? (float)atof(e) : 0.0f;
   }
   return bias;
}

static uint32_t
radv_get_max_anisotropy(const struct radv_compiler_info *compiler_info, const struct vk_sampler_state *sampler_state)
{
   if (compiler_info->key.force_aniso >= 0)
      return compiler_info->key.force_aniso;

   if (sampler_state->anisotropy_enable && sampler_state->max_anisotropy > 1.0f) {
      uint32_t aniso = (uint32_t)sampler_state->max_anisotropy;
      const int cap = radv_xclipse_aniso_cap();
      if (cap >= 0 && aniso > (uint32_t)cap)
         aniso = (uint32_t)cap;
      return aniso;
   }

   return 0;
}
''')
patch("src/amd/vulkan/radv_sampler.c",
      ".lod_bias = sampler_state->mip_lod_bias,",
      ".lod_bias = sampler_state->mip_lod_bias + (sampler_state->max_lod > 0.0f ? radv_xclipse_lod_bias() : 0.0f),")

# 2) Paketname, damit der Treiber in der App von der Originalversion zu unterscheiden ist.
patch("android/package.py",
      "'name': 'RADV Xclipse (Mesa %s%s)' % (mesa_version, suffix),",
      "'name': 'RADV Xclipse MaxPerf v2 (Mesa %s%s)' % (mesa_version, suffix),")
