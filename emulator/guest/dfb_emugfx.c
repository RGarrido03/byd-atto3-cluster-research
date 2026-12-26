/* Minimal DirectFB gfxdriver for the emulator: advertises no acceleration so
 * DirectFB's software renderer paints into the fbdev system surface. */
#include <stdio.h>
#include <directfb.h>
#include <core/gfxcard.h>
#include <core/graphics_driver.h>

DFB_GRAPHICS_DRIVER( emugfx )

static int driver_probe( CoreGraphicsDevice *device )
{
    (void)device;
    return 1;
}

static void driver_get_info( CoreGraphicsDevice *device, GraphicsDriverInfo *info )
{
    (void)device;
    snprintf(info->name, DFB_GRAPHICS_DRIVER_INFO_NAME_LENGTH, "Emulator Software Driver");
    snprintf(info->vendor, DFB_GRAPHICS_DRIVER_INFO_VENDOR_LENGTH, "byd-cluster-emu");
    info->version.major = 0;
    info->version.minor = 1;
    info->driver_data_size = 0;
    info->device_data_size = 0;
}

static DFBResult driver_init_driver( CoreGraphicsDevice *device,
                                     GraphicsDeviceFuncs *funcs,
                                     void *driver_data, void *device_data,
                                     CoreDFB *core )
{
    (void)device; (void)funcs; (void)driver_data; (void)device_data; (void)core;
    return DFB_OK;
}

static DFBResult driver_init_device( CoreGraphicsDevice *device,
                                     GraphicsDeviceInfo *info,
                                     void *driver_data, void *device_data )
{
    (void)device; (void)driver_data; (void)device_data;
    snprintf(info->name, DFB_GRAPHICS_DEVICE_INFO_NAME_LENGTH, "Software Rasterizer");
    snprintf(info->vendor, DFB_GRAPHICS_DEVICE_INFO_VENDOR_LENGTH, "Emulator");
    info->caps.flags = 0;
    info->caps.accel = DFXL_NONE;
    info->caps.blitting = DSBLIT_NOFX;
    info->caps.drawing = DSDRAW_NOFX;
    info->caps.clip = 0;
    return DFB_OK;
}

static void driver_close_device( CoreGraphicsDevice *device,
                                 void *driver_data, void *device_data )
{
    (void)device; (void)driver_data; (void)device_data;
}

static void driver_close_driver( CoreGraphicsDevice *device, void *driver_data )
{
    (void)device; (void)driver_data;
}
