#pragma once

#include <vice/runtime/standard_gameplay_camera.hpp>
#include <algorithm>
#include <cmath>
namespace hialeah {
using namespace vice::runtime::module;
constexpr EntityId id(unsigned n) {
    EntityId result{{0xa9,0xea,0x1e,0xa0,0x4b,0x51,0x4d,0xbd,0x91,0xc8,0,0,0,0,0,0}};
    result.bytes[15]=static_cast<std::uint8_t>(n);
    return result;
}
class FirstPersonWalk : public Game {
    bool forward_=false, back_=false, left_=false, right_=false, focused_=true;
    float yaw_=0, pitch_=0;
public:
    bool on_start(Context& context) override {
        CharacterSnapshot character;
        CameraPose camera;
        if (context.read_character(id(3),character) != Result::success ||
            context.read_camera_pose(id(4),camera) != Result::success) {
            return false;
        }
        if(camera.size<sizeof(camera))return false;
        double norm=0;for(float q:camera.rotation){if(!std::isfinite(q))return false;norm+=double(q)*q;}
        if(std::abs(norm-1.)>.0001)return false;
        const auto [x,y,z,w] = camera.rotation;
        // Preserve Hialeah's authored camera-space yaw convention. Shared
        // helpers accept view-forward gameplay yaw (camera yaw minus pi).
        yaw_ = std::atan2(2.0F*(w*y+x*z), 1.0F-2.0F*(x*x+y*y));
        pitch_ = std::asin(std::clamp(2.0F*(w*x-y*z), -1.0F, 1.0F));
        return true;
    }
    void on_event(Context& context,const Event& event) override {
        if(event.kind==EventKind::window_focus_changed) {
            focused_=(event.flags&1U)!=0;
            forward_=back_=left_=right_=false;
            if(!focused_)(void)context.control_character(id(3),{});
            return;
        }
        if(!focused_)return;
        if(event.kind==EventKind::mouse_move) {
            const float dx=static_cast<float>(event.delta_x),dy=static_cast<float>(event.delta_y);
            if(!std::isfinite(dx)||!std::isfinite(dy))return;
            yaw_=gameplay::wrap(yaw_-dx*0.002F);
            pitch_=std::clamp(pitch_-dy*0.002F,-1.45F,1.45F);
        }
        if(event.kind!=EventKind::key)return;
        const auto key=static_cast<Key>(event.code);
        const bool pressed=(event.flags&1U)!=0;
        if(key==Key::w)forward_=pressed;
        if(key==Key::s)back_=pressed;
        if(key==Key::a)left_=pressed;
        if(key==Key::d)right_=pressed;
    }
    void on_update(Context& context,double) override {
        const float forward=static_cast<float>(forward_)-static_cast<float>(back_);
        const float right=static_cast<float>(right_)-static_cast<float>(left_);
        // This is Hialeah's intentional FPS profile, not the CRASHOUT
        // walk/jog/sprint/chase response. Share camera-relative math without
        // replacing its direct 3 m/s control or authored eye/pitch/mouse feel.
        const float heading=yaw_-gameplay::pi;
        const auto move=gameplay::camera_relative({right,forward},heading);
        (void)context.control_character(id(3),{3.0F*move.x,0,3.0F*move.y});
        EntitySnapshot player;
        if(context.read_entity(id(3),player)!=Result::success||
           !std::isfinite(player.position[0])||!std::isfinite(player.position[1])||!std::isfinite(player.position[2]))return;
        CameraPose camera;
        camera.position[0]=player.position[0];
        camera.position[1]=player.position[1]+1.6;
        camera.position[2]=player.position[2];
        const auto q=gameplay::view_rotation(heading,pitch_);
        camera.rotation[0]=q.x;camera.rotation[1]=q.y;camera.rotation[2]=q.z;camera.rotation[3]=q.w;
        (void)context.set_camera_pose(id(4),camera);
    }
    void on_frame(Context&,Frame& frame) override {frame.clear_color={0.03F,0.03F,0.03F,1};}
};
}
