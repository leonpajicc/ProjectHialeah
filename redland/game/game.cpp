#include "../../game/first_person.hpp"

namespace {
using namespace vice::runtime::module;

class Redland final : public hialeah::FirstPersonWalk {
    static constexpr double band_height = 4.0;
    static constexpr double fall_speed = 8.4;
    static constexpr unsigned band_count = 3;
    std::uint64_t rain_region_ = 0;
    double rain_offset_ = 0.0;

public:
    bool on_start(Context& context) override {
        EntitySnapshot rain;
        if (context.read_entity(hialeah::id(0x31), rain) == Result::success)
            rain_region_ = rain.region;
        return FirstPersonWalk::on_start(context);
    }

    void on_update(Context& context, double seconds) override {
        FirstPersonWalk::on_update(context, seconds);
        if (rain_region_ == 0) return;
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
