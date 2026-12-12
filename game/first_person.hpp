#pragma once

#include <vice/runtime/module_api.hpp>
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
    bool forward_=false, back_=false, left_=false, right_=false;
    float yaw_=0, pitch_=0;
protected:
    virtual Vector3 ground_transport(Context&, const EntitySnapshot&) { return {}; }

public:
    bool on_start(Context& context) override {
        CharacterSnapshot character;
        CameraPose camera;
        if (context.read_character(id(3),character) != Result::success ||
            context.read_camera_pose(id(4),camera) != Result::success) {
            return false;
        }
        const auto [x,y,z,w] = camera.rotation;
        yaw_ = std::atan2(2.0F*(w*y+x*z), 1.0F-2.0F*(x*x+y*y));
        pitch_ = std::asin(std::clamp(2.0F*(w*x-y*z), -1.0F, 1.0F));
        return true;
    }
    void on_event(Context& context,const Event& event) override {
        if(event.kind==EventKind::window_focus_changed && !(event.flags&1U)) {
            forward_=back_=left_=right_=false;
            (void)context.control_character(id(3),{});
            return;
        }
        if(event.kind==EventKind::mouse_move) {
            yaw_=std::remainder(yaw_-static_cast<float>(event.delta_x)*0.002F,6.283185307F);
            pitch_=std::clamp(pitch_-static_cast<float>(event.delta_y)*0.002F,-1.45F,1.45F);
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
        const float speed=3.0F/std::max(1.0F,std::hypot(forward,right));
        EntitySnapshot player;
        if(context.read_entity(id(3),player)!=Result::success)return;
        const auto transport = ground_transport(context, player);
        (void)context.control_character(id(3),{
            transport.x + speed*(-forward*std::sin(yaw_)+right*std::cos(yaw_)),0,
            transport.z + speed*(-forward*std::cos(yaw_)-right*std::sin(yaw_))});
        CameraPose camera;
        camera.position[0]=player.position[0];
        camera.position[1]=player.position[1]+1.6;
        camera.position[2]=player.position[2];
        const float sy=std::sin(yaw_*0.5F),cy=std::cos(yaw_*0.5F);
        const float sp=std::sin(pitch_*0.5F),cp=std::cos(pitch_*0.5F);
        camera.rotation[0]=cy*sp; camera.rotation[1]=sy*cp;
        camera.rotation[2]=-sy*sp; camera.rotation[3]=cy*cp;
        (void)context.set_camera_pose(id(4),camera);
    }
    void on_frame(Context&,Frame& frame) override {frame.clear_color={0.03F,0.03F,0.03F,1};}
};
}
