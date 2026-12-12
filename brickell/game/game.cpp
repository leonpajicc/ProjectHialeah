#include "../../game/first_person.hpp"
#include "../assets/weather_bindings.hpp"
#include "../assets/escalator_bindings.hpp"

#include <iterator>

namespace {
using namespace vice::runtime::module;
namespace bindings = brickell_weather;
using brickell_escalators::Track;

double incline_length(const Track& track) {
    return std::hypot(track.top - track.incline, track.rise);
}

double deck_height(const Track& track, double north) {
    return track.rise * std::clamp((north - track.incline) / (track.top - track.incline), 0.0, 1.0);
}

double deck_north(const Track& track, double distance, double slope_length) {
    const double slope_distance = distance - (track.incline - track.bottom);
    if (slope_distance < 0) return track.bottom + distance;
    if (slope_distance < slope_length)
        return track.incline + slope_distance * (track.top - track.incline) / slope_length;
    return track.top + slope_distance - slope_length;
}


class BrickellWalk final : public hialeah::FirstPersonWalk {
    bool transition_ = false;
    bool rain_requested_ = false;
    bool wet_ = false;
    float rain_ = 0;
    double fall_offset_ = 0;
    double belt_time_ = 0;
    double gravity_step_ = 0;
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

    void animate_escalators(Context& context, double seconds) {
        belt_time_ += seconds;
        for (const auto& track : brickell_escalators::tracks) {
            const double slope = incline_length(track);
            const double length = track.incline - track.bottom + slope + track.exit_north - track.top;
            const double spacing = length / track.steps.size();
            const double travel = std::fmod(belt_time_ * track.speed, length);
            for (std::size_t index = 0; index != track.steps.size(); ++index) {
                const double distance = std::fmod((index + .5) * spacing + track.direction * travel + length, length);
                const double north = deck_north(track, distance, slope);
                RenderMeshPose pose;
                pose.position[0] = track.east;
                pose.position[1] = deck_height(track, north);
                pose.position[2] = -north;
                (void)context.set_render_mesh_pose(track.steps[index], pose);
            }
        }
    }

protected:
    Vector3 ground_transport(Context& context, const EntitySnapshot& player) override {
        const auto [east, elevation, south] = player.position;
        const double north = -south;
        for (const auto& track : brickell_escalators::tracks) {
            if (std::abs(east - track.east) > track.width * .5 ||
                north < track.bottom || north > track.exit_north ||
                std::abs(elevation - deck_height(track, north)) > .23) continue;
            CharacterSnapshot rider;
            if (context.read_character(hialeah::id(3), rider) != Result::success ||
                rider.ground_state != CharacterGroundState::grounded) return {};
            double horizontal_speed = track.speed;
            if (north > track.incline && north < track.top) {
                const double slope = incline_length(track);
                const double cosine = (track.top - track.incline) / slope;
                const double sine = track.rise / slope;
                // The capsule controller projects uphill intent and gravity onto
                // the ramp. Match the belt's along-slope speed after projection.
                horizontal_speed = track.direction > 0
                    ? (track.speed + gravity_step_ * sine) / cosine : track.speed * cosine;
            }
            return {0, 0, static_cast<float>(-track.direction * horizontal_speed)};
        }
        return {};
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
        gravity_step_ = 9.81 * seconds;
        FirstPersonWalk::on_update(context, seconds);
        animate_escalators(context, seconds);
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
