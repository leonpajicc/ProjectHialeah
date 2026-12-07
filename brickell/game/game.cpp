#include "../../game/first_person.hpp"
#include "../assets/weather_bindings.hpp"

#include <iterator>

namespace {
using namespace vice::runtime::module;
namespace bindings = brickell_weather;

class BrickellWalk final : public hialeah::FirstPersonWalk {
    bool transition_ = false;
    bool rain_requested_ = false;
    bool wet_ = false;
    float rain_ = 0;
    double fall_offset_ = 0;
    std::uint64_t region_ = 0;

    void weather(Context& context, double seconds) {
        const float target = rain_requested_ ? 1.0F : 0.0F;
        const float rate = static_cast<float>(seconds) / 2.5F;
        rain_ += std::clamp(target - rain_, -rate, rate);
        const bool wet = rain_ >= .5F;
        if (wet_ != wet) {
            (void)context.set_camera_environment(hialeah::id(4), wet ? bindings::rain_sky : bindings::clear_sky);
            for (const auto road : bindings::roads)
                (void)context.set_render_material(road, wet ? bindings::wet_road : bindings::dry_road);
            wet_ = wet;
        }
        LightControl sun;
        std::copy(std::begin(bindings::sun_rotation), std::end(bindings::sun_rotation), sun.rotation);
        sun.intensity = std::lerp(bindings::sun_power, .17F, rain_);
        sun.color = {1, 1, 1};
        (void)context.control_light(bindings::native_sun, sun);
        transition_ = rain_ != target;
    }

    void rain_bands(Context& context, double seconds) {
        if (!wet_) return;
        CameraPose camera;
        if (context.read_camera_pose(hialeah::id(4), camera) != Result::success) return;
        const auto [x, y, z] = camera.position;
        SolidRayQuery shelter;
        shelter.region = region_;
        shelter.origin[0] = x;
        shelter.origin[1] = y;
        shelter.origin[2] = z;
        shelter.direction = {-.15F, 1, .08F};
        shelter.max_distance = 32;
        shelter.excluded = hialeah::id(3);
        SolidRaySnapshot hit;
        const bool covered = context.raycast_solid(shelter, hit) == Result::success && hit.hit;
        constexpr double band_height = 4;
        constexpr double loop = band_height * bindings::bands.size();
        fall_offset_ = std::fmod(fall_offset_ + seconds * 9, loop);
        for (std::size_t index = 0; index != bindings::bands.size(); ++index) {
            const double offset = std::fmod(band_height * index + loop - fall_offset_, loop) - 4;
            RenderMeshPose pose;
            pose.position[0] = x - offset * .15;
            pose.position[1] = covered ? -48 : y + offset;
            pose.position[2] = z + offset * .08;
            (void)context.set_render_mesh_pose(bindings::bands[index], pose);
        }
    }

public:
    bool on_start(Context& context) override {
        EntitySnapshot band;
        if (context.read_entity(bindings::bands[0], band) != Result::success) return false;
        region_ = band.region;
        return FirstPersonWalk::on_start(context);
    }

    void on_event(Context& context, const Event& event) override {
        FirstPersonWalk::on_event(context, event);
        if (event.kind != EventKind::key || !(event.flags & 1U)) return;
        const auto key = static_cast<Key>(event.code);
        if (key != Key::digit_1 && key != Key::digit_6) return;
        rain_requested_ = key == Key::digit_6;
        transition_ = true;
        if (key == Key::digit_1 && !wet_)
            (void)context.set_camera_environment(hialeah::id(4), bindings::clear_sky);
    }

    void on_update(Context& context, double seconds) override {
        FirstPersonWalk::on_update(context, seconds);
        const bool previously_wet = wet_;
        if (transition_) weather(context, seconds);
        if (previously_wet && !wet_) {
            for (const auto band : bindings::bands) {
                RenderMeshPose pose;
                pose.position[1] = -48;
                (void)context.set_render_mesh_pose(band, pose);
            }
        }
        rain_bands(context, seconds);
    }
};
}

VICE_GAME_MODULE(BrickellWalk)
