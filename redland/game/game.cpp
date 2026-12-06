#include "../../game/first_person.hpp"

namespace {
using namespace vice::runtime::module;

class Redland final : public hialeah::FirstPersonWalk {
    static constexpr double band_height = 4.0;
    static constexpr double fall_speed = 8.4;
    static constexpr unsigned band_count = 3;
    std::uint64_t rain_region_ = 0;
    double rain_offset_ = 0.0;
    bool unified_ = false;
    bool rain_requested_ = false;
    bool wet_surfaces_ = false;
    float rain_amount_ = 0.0F;

    static constexpr EntityId dry_road{{0xd4, 0xa3, 0xd1, 0x3d, 0x89, 0x22, 0x57, 0xdb,
                                        0xb0, 0x30, 0xa0, 0xd6, 0xae, 0x21, 0xe3, 0xf9}};
    static constexpr EntityId calm_water{{0x5f, 0x3c, 0x0f, 0x30, 0xec, 0xcf, 0x5f, 0xc6,
                                          0x87, 0xc7, 0x58, 0xf1, 0xfe, 0xc3, 0x94, 0x70}};

    void update_weather(Context& context, double seconds) {
        const float target = rain_requested_ ? 1.0F : 0.0F;
        const float step = static_cast<float>(seconds) / 3.0F;
        rain_amount_ += std::clamp(target - rain_amount_, -step, step);
        (void)context.control_audio(hialeah::id(0x34), .41F*rain_amount_, 1.0F, rain_requested_ || rain_amount_ > 0);

        const bool wet = rain_amount_ >= .5F;
        if (wet != wet_surfaces_) {
            (void)context.set_render_material(hialeah::id(0x36), wet ? hialeah::id(0x38) : dry_road);
            (void)context.set_render_material(hialeah::id(0x37), wet ? hialeah::id(0x39) : calm_water);
            (void)context.set_camera_environment(hialeah::id(4), hialeah::id(wet ? 0x3b : 0x3a));
            wet_surfaces_ = wet;
        }

        // Daylight completes a cycle over 24 real-time minutes of World time.
        WorldClockSnapshot clock;
        if (context.read_world_clock(clock) != Result::success || clock.ticks_per_second == 0) return;
        constexpr double radians = 3.141592653589793 / 180.0;
        const double time = static_cast<double>(clock.ticks) / static_cast<double>(clock.ticks_per_second);
        const double day = std::fmod(time, 1440.0) / 1440.0 * 2 * 3.141592653589793;
        // The starting pose and radiance match SITE_DAYLIGHT in weather.py.
        const double elevation = std::asin(std::sin(47.856445*radians) * std::cos(day));
        const double yaw = -124.760733*radians + day;
        const float sy = static_cast<float>(std::sin(yaw*.5));
        const float cy = static_cast<float>(std::cos(yaw*.5));
        const float sp = static_cast<float>(std::sin(-elevation*.5));
        const float cp = static_cast<float>(std::cos(-elevation*.5));
        const float altitude = static_cast<float>(std::max(0.0, std::sin(elevation)));
        const float horizon = 1.0F - std::min(1.0F, altitude * 2);
        LightControl sun;
        sun.rotation[0] = cy*sp; sun.rotation[1] = sy*cp;
        sun.rotation[2] = -sy*sp; sun.rotation[3] = cy*cp;
        sun.color = {1, .92F - .18F*horizon, .81F - .4F*horizon};
        sun.intensity = 3.91117F*altitude*(1.0F-.95F*rain_amount_);
        sun.enabled = altitude > 0 ? 1U : 0U;
        (void)context.control_light(hialeah::id(0x35), sun);
    }

public:
    bool on_start(Context& context) override {
        EntitySnapshot rain;
        if (context.read_entity(hialeah::id(0x31), rain) == Result::success)
            rain_region_ = rain.region;
        AudioSnapshot rain_audio;
        if (context.read_audio(hialeah::id(0x34), rain_audio) == Result::success) {
            unified_ = true;
            rain_requested_ = rain_audio.playing != 0;
            rain_amount_ = std::clamp(rain_audio.gain / .41F, 0.0F, 1.0F);
            wet_surfaces_ = rain_amount_ >= .5F;
        }
        return FirstPersonWalk::on_start(context);
    }

    void on_event(Context& context, const Event& event) override {
        FirstPersonWalk::on_event(context, event);
        if (!unified_ || event.kind != EventKind::key || !(event.flags & 1U)) return;
        const auto key = static_cast<Key>(event.code);
        if (key == Key::digit_1) rain_requested_ = false;
        if (key == Key::digit_2) rain_requested_ = true;
    }

    void on_update(Context& context, double seconds) override {
        FirstPersonWalk::on_update(context, seconds);
        if (unified_) update_weather(context, seconds);
        if (rain_region_ == 0) return;
        if (unified_ && rain_amount_ < .08F) {
            for (unsigned index = 0; index != band_count; ++index) {
                RenderMeshPose pose;
                pose.position[1] = -40;
                (void)context.set_render_mesh_pose(hialeah::id(0x31 + index), pose);
            }
            return;
        }
        CameraPose camera;
        if (context.read_camera_pose(hialeah::id(4), camera) != Result::success) return;
        const auto [x,y,z] = camera.position;
        rain_offset_ = std::fmod(rain_offset_ + fall_speed * seconds, band_height * band_count);
        SolidRayQuery roof_ray;
        roof_ray.region = rain_region_;
        roof_ray.origin[0] = x;
        roof_ray.origin[1] = y;
        roof_ray.origin[2] = z;
        roof_ray.direction = {-.15F,1,.08F};
        roof_ray.max_distance = 32;
        roof_ray.excluded = hialeah::id(3);
        SolidRaySnapshot roof;
        const bool covered = context.raycast_solid(roof_ray,roof) == Result::success && roof.hit != 0;
        for (unsigned index = 0; index != band_count; ++index) {
            const double altitude = std::fmod(index * band_height + band_height * band_count -
                                              rain_offset_, band_height * band_count) - 4.0;
            RenderMeshPose pose;
            pose.position[0] = x - altitude * 0.15;
            pose.position[1] = covered ? -30.0 : altitude;
            pose.position[2] = z + altitude * 0.08;
            (void)context.set_render_mesh_pose(hialeah::id(0x31 + index), pose);
        }
    }
};
}

VICE_GAME_MODULE(Redland)
