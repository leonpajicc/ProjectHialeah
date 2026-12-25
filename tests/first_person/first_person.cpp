#include "../../game/first_person.hpp"
#include <array>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
using namespace vice::runtime::module;
void check(bool ok,const char* note){if(!ok){std::cerr<<note<<'\n';std::exit(1);}}
struct Host {
 HostApi api{};CameraPose initial{},last{};Vector3 movement{};unsigned poses=0;
 Host(){
  api.context=this;
  api.read_character=[](void*,EntityId,CharacterSnapshot*p)noexcept{*p={};return Result::success;};
  api.read_camera_pose=[](void*p,EntityId,CameraPose*v)noexcept{*v=static_cast<Host*>(p)->initial;return Result::success;};
  api.read_entity=[](void*,EntityId,EntitySnapshot*p)noexcept{*p={};p->position[0]=2;p->position[1]=3;p->position[2]=4;return Result::success;};
  api.control_character=[](void*p,EntityId,Vector3 v,float)noexcept{static_cast<Host*>(p)->movement=v;return Result::success;};
  api.set_camera_pose=[](void*p,EntityId,const CameraPose*v)noexcept{auto&h=*static_cast<Host*>(p);h.last=*v;++h.poses;return Result::success;};
 }
};
std::array<float,4> old_rotation(float yaw,float pitch){
 const float sy=std::sin(yaw*.5F),cy=std::cos(yaw*.5F),sp=std::sin(pitch*.5F),cp=std::cos(pitch*.5F);
 return {cy*sp,sy*cp,-sy*sp,cy*cp};
}
void verify(const Host&h,float yaw,float pitch,float forward,float right){
 const float speed=3.F/std::max(1.F,std::hypot(forward,right));
 check(std::abs(h.movement.x-speed*(-forward*std::sin(yaw)+right*std::cos(yaw)))<.000003F,"original exact FPS strafe/forward intent");
 check(std::abs(h.movement.z-speed*(-forward*std::cos(yaw)-right*std::sin(yaw)))<.000003F,"original exact FPS move intent");
 const auto q=old_rotation(yaw,pitch);float dot=0;for(unsigned j=0;j<4;++j)dot+=q[j]*h.last.rotation[j];
 check(std::abs(std::abs(dot)-1.F)<.000003F,"original FPS orientation up to quaternion sign");
 check(h.last.position[0]==2&&std::abs(h.last.position[1]-4.6)<.000001&&h.last.position[2]==4,"original 1.6 meter eye");
}
int main(){
 for(int a=-8;a<=8;++a)for(int b=-3;b<=3;++b){
  Host h;const auto initial=old_rotation(a*.37F,b*.23F);
  std::copy(initial.begin(),initial.end(),h.initial.rotation);
  Context c(&h.api);hialeah::FirstPersonWalk game;check(game.on_start(c),"start actual Hialeah module");
  const auto [x,y,z,w]=h.initial.rotation;
  float yaw=std::atan2(2.F*(w*y+x*z),1.F-2.F*(x*x+y*y));
  float pitch=std::asin(std::clamp(2.F*(w*x-y*z),-1.F,1.F));
  auto key=[&](Key k,bool down){Event e{};e.kind=EventKind::key;e.code=static_cast<std::uint32_t>(k);e.flags=down?1U:0U;game.on_event(c,e);};
  key(Key::w,true);key(Key::d,true);game.on_update(c,1./120);verify(h,yaw,pitch,1,1);
  Event mouse{};mouse.kind=EventKind::mouse_move;mouse.delta_x=67;mouse.delta_y=-1300;game.on_event(c,mouse);
  yaw=std::remainder(yaw-67*.002F,6.283185307F);pitch=std::clamp(pitch+1300*.002F,-1.45F,1.45F);
  game.on_update(c,1./120);verify(h,yaw,pitch,1,1);
  mouse.delta_x=std::numeric_limits<double>::quiet_NaN();mouse.delta_y=0;game.on_event(c,mouse);
  key(Key::w,false);key(Key::d,false);key(Key::s,true);key(Key::a,true);game.on_update(c,1./120);verify(h,yaw,pitch,-1,-1);
  Event focus{};focus.kind=EventKind::window_focus_changed;game.on_event(c,focus);key(Key::w,true);game.on_update(c,1./120);verify(h,yaw,pitch,0,0);
  focus.flags=1;game.on_event(c,focus);key(Key::w,true);game.on_update(c,1./120);verify(h,yaw,pitch,1,0);
 }
 Host h;h.initial.rotation[3]=std::numeric_limits<float>::quiet_NaN();Context c(&h.api);hialeah::FirstPersonWalk bad;check(!bad.on_start(c),"invalid camera fails closed");
 std::cout<<"PASS Hialeah authored FPS profile parity: 119 viewpoints, WASD, exact speed/yaw/pitch/eye, invalid input and focus recovery\n";
}
